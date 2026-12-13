"""Refresh only the release section of the public XXV.CC profile."""

import json
from pathlib import Path
import re
import subprocess
from time import sleep


README = Path(__file__).resolve().parents[1] / 'README.md'
PROJECTS = (
    ('codex-chime', '安装叮咚', 'VS Code (Win)'),
    ('linux-temp-admin', '临时 SSH', '到期自动撤权'),
    ('security-update-notify', '安全更新', '装补丁并提醒重启'),
    ('flowguard', '流量管理', '用量提醒与限速'),
    ('cf-isp-dns', '分线解析', '同步 IP 到华为云'),
    ('Tweet-Watcher-v2', 'X → Telegram', ''),
)
STORE = 'https://marketplace.visualstudio.com/items?itemName=Longlan.codex-chime'
BASE = 'https://github.com/xxvcc'
START, END = '<!-- releases:start -->', '<!-- releases:end -->'


def fetch_repositories():
    # A single GitHub query keeps the six projects in one snapshot.
    fields = 'tagName isDraft isPrerelease'
    query = 'query {\n' + '\n'.join(
        f'p{i}: repository(owner:"xxvcc", name:"{name}") {{\n'
        f'  latestRelease {{ {fields} }}\n'
        f'  releases(first:10, orderBy:{{field:CREATED_AT, direction:DESC}}) {{ nodes {{ {fields} }} }}\n'
        '}' for i, (name, _, _) in enumerate(PROJECTS)
    ) + '\n}'
    for attempt in range(3):
        try:
            result = subprocess.check_output(
                ['gh', 'api', 'graphql', '-f', 'query=' + query], text=True, timeout=30
            )
            data = json.loads(result)['data']
            return {name: data[f'p{i}'] for i, (name, _, _) in enumerate(PROJECTS)}
        except (subprocess.SubprocessError, json.JSONDecodeError):
            if attempt == 2:
                raise
            sleep(3 * (attempt + 1))


def version_link(name, repository):
    release = repository['latestRelease']
    if release is None:
        release = next((item for item in repository['releases']['nodes']
                        if not item['isDraft'] and item['isPrerelease']), None)
    if not release or release['isDraft']:
        raise ValueError(f'No published release for {name}')
    tag = release['tagName']
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._+-]{0,79}', tag):
        raise ValueError(f'Unexpected release tag for {name}')
    prefix = '预览 ' if release['isPrerelease'] else ''
    return f'[{prefix}{tag}]({BASE}/{name}/releases/tag/{tag})'


def render(repos):
    name, label, platform = PROJECTS[0]
    lines = [
        'Codex 任务完成响一声，等你回复响两声。<br>'
        f'**[{label}]({STORE})** · [源码]({BASE}/{name}) · {version_link(name, repos[name])}　{platform}',
        '', '### 我的开源工具箱', '',
    ]
    for name, label, summary in PROJECTS[1:]:
        link = version_link(name, repos[name])
        detail = f'　{summary}' if summary else ''
        lines.append(f'- [{label}]({BASE}/{name}){detail} · {link}')
    return '\n'.join(lines)


def replace_section(text, content):
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise ValueError('Expected a single, ordered release block')
    return text.partition(START)[0] + START + '\n' + content + '\n' + END + text.partition(END)[2]


if __name__ == '__main__':
    before = README.read_text(encoding='utf-8')
    after = replace_section(before, render(fetch_repositories()))
    if after != before:
        README.write_text(after, encoding='utf-8')
        print('Updated release links.')
    else:
        print('Release links are current.')

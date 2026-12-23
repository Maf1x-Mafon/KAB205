"""Assemble a standalone KAB205 release without touching installed data."""
from argparse import ArgumentParser
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
TYPES = {'.py', '.html', '.css', '.js', '.json', '.txt', '.png', '.svg'}


def build(destination):
    destination = Path(destination).resolve()
    if destination.exists() or destination.is_relative_to(ROOT / 'src'):
        raise ValueError('Выберите новый каталог вне src. Установленные версии не перезаписываются.')
    sources = {}
    for path in sorted((ROOT / 'src').rglob('*')):
        if path.is_symlink():
            raise ValueError(f'Символическая ссылка в исходниках: {path}')
        if path.is_dir() or '__pycache__' in path.parts:
            continue
        if path.suffix not in TYPES or path.name == 'roster.txt':
            raise ValueError(f'Неизвестный ресурс: {path}')
        if path.name in sources:
            raise ValueError(f'Совпадают имена: {path} и {sources[path.name]}')
        sources[path.name] = path
    for required in ('admin_login.py', 'portal.py', 'bootstrap.py', 'portal.css', 'python.html'):
        if required not in sources:
            raise ValueError(f'Нет файла {required}')
    sources['examples/linux.html'] = ROOT / 'examples/linux.html'
    sources['requirements.txt'] = ROOT / 'requirements.txt'
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as tmp:
        stage = Path(tmp) / 'release'
        (stage / 'examples').mkdir(parents=True)
        for relative, source in sources.items():
            copyfile(source, stage / relative)
        stage.rename(destination)
    return destination


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('output', nargs='?', default=ROOT / 'dist')
    args = parser.parse_args()
    try:
        print(build(args.output))
    except (OSError, ValueError) as error:
        parser.error(str(error))

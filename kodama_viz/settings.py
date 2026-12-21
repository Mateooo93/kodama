"""Load Kodama defaults, user preferences and command-line overrides."""
import argparse
from importlib.metadata import PackageNotFoundError, version
import os
from pathlib import Path
import tomllib

PALETTES = ('violet','mint','amber')
MODES = ('eclipse','halo','stereo','dusk','steady','saturn')
TEMPLATE = Path(__file__).resolve().with_name('config.example.toml')


def config_path():
    root = os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config'
    return Path(root)/'kodama/config.toml'


def source_name(value):
    kind, sep, name = value.partition(':')
    if value in ('desktop','spotifast'):
        return value
    if sep and name.strip() and (kind in ('app','sink') or
                                 (kind == 'stream' and name.isdecimal())):
        return value
    raise ValueError('source must be desktop, spotifast, app:NAME, sink:NAME or stream:ID')


def options(argv=None):
    parser = argparse.ArgumentParser(description='Kodama • visualize local Linux playback')
    try:
        release = version('kodama-viz')
    except PackageNotFoundError:
        release = 'source checkout'
    parser.add_argument('--version',action='version',version=f'Kodama {release}')
    parser.add_argument('--config',type=Path,help=f'TOML file (default: {config_path()})',
                        default=None)
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--init-config',action='store_true',help='write starter settings and exit')
    action.add_argument('--list-sources',action='store_true',help='show outputs, apps and players')
    parser.add_argument('--source',help='desktop, spotifast, app:NAME, sink:NAME or stream:ID')
    parser.add_argument('--player',help='auto, none, spotifast or an MPRIS player name')
    parser.add_argument('--mode',choices=MODES)
    parser.add_argument('--palette',choices=PALETTES)
    parser.add_argument('--offset',type=int,help='signed sync adjustment in milliseconds')
    parser.add_argument('--controls',action=argparse.BooleanOptionalAction,default=None)
    args = parser.parse_args(argv)
    path = args.config or config_path()
    try:
        if args.init_config:
            path.parent.mkdir(parents=True,exist_ok=True)
            template = TEMPLATE.read_bytes()
            with path.open('xb') as f:
                f.write(template)
            print(f'Created {path}')
            return args
        if args.list_sources:
            return args
        values = tomllib.loads(TEMPLATE.read_text())
        if args.config or path.exists():
            with path.open('rb') as f:
                custom = tomllib.load(f)
            for key,value in custom.items():
                if key not in values:
                    raise ValueError(f'unknown setting {key!r}')
                if type(value) is not type(values[key]):
                    raise ValueError(f'{key} must be {type(values[key]).__name__}')
                values[key] = value
        for key,value in values.items():
            if getattr(args,key) is None:
                setattr(args,key,value)
        source_name(args.source)
        if not args.player.strip():
            raise ValueError('player cannot be empty')
        if args.mode not in MODES or args.palette not in PALETTES:
            raise ValueError('unknown mode or palette (see --help)')
        if not -750 <= args.offset <= 750:
            raise ValueError('offset must be between -750 and 750 ms')
    except (OSError,ValueError) as error:
        parser.error(f'{path}: {error}')
    return args

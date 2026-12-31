"""Load Kodama defaults, user preferences and command-line overrides."""
import argparse
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
import tomllib

PALETTES = ('violet','mint','amber','natural','classic-violet','classic-mint','classic-amber')
MODES = ('eclipse','halo','stereo','dusk','steady','saturn','vortex',
         'singularity','rush','phoenix','nebula','rain','prism')
CHOICES = MODES + ("auto",)
MODE_KEYS = b'1234567890-=v'
TEMPLATE = Path(__file__).resolve().with_name('config.example.toml')


def config_path():
    root = os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config'
    return Path(root)/'kodama/config.toml'


def state_path(profile):
    root = os.environ.get('XDG_STATE_HOME') or Path.home()/'.local/state'
    suffix = '-' + sha256(os.fsencode(profile.resolve())).hexdigest()[:16] if profile else ''
    return Path(root)/'kodama'/('last-mode'+suffix)


def current_mode(name):
    if name == 'aurora':
        return 'rush'
    if name in ('sakura','tide'):
        return 'phoenix'
    return 'vortex' if name in ('flux','horizon','bloom','drift') else name


def restored_mode(path, default):
    try:
        saved_default, mode = path.read_text().split()
    except (OSError, ValueError):
        return default
    mode = current_mode(mode)
    return mode if current_mode(saved_default) == default and mode in CHOICES else default


def remember_mode(args, mode):
    path = args.state_path
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = NamedTemporaryFile(dir=path.parent, mode='w', delete=False)
        try:
            with temp:
                temp.write(f'{args.default_mode} {mode}\n')
            os.replace(temp.name, path)
        finally:
            Path(temp.name).unlink(missing_ok=True)
    except OSError:
        pass


def source_name(value):
    kind, sep, name = value.partition(':')
    if value in ('desktop','spotifast','soloist','auto'):
        return value
    if sep and name.strip() and (kind in ('app','sink') or
                                 (kind == 'stream' and name.isdecimal())):
        return value
    raise ValueError('source must be auto, desktop, spotifast, soloist, app:NAME, sink:NAME or stream:ID')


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
    parser.add_argument('--source',help='auto, desktop, spotifast, soloist, app:NAME, sink:NAME or stream:ID')
    parser.add_argument('--player',help='auto, none, spotifast or an MPRIS player name')
    parser.add_argument('--mode',type=current_mode,choices=CHOICES)
    parser.add_argument('--palette',choices=PALETTES)
    parser.add_argument('--offset',type=int,help='signed sync adjustment in milliseconds')
    parser.add_argument('--controls',action=argparse.BooleanOptionalAction,default=None)
    parser.add_argument('--cinematic',action=argparse.BooleanOptionalAction,default=None,
                        help='fill the terminal with the visualization')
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
            custom.pop("album_colors", None)  # Retired setting in older profiles.
            for key,value in custom.items():
                if key not in values:
                    raise ValueError(f'unknown setting {key!r}')
                if type(value) is not type(values[key]):
                    raise ValueError(f'{key} must be {type(values[key]).__name__}')
                values[key] = value
        args.state_path = state_path(args.config)
        args.default_mode = current_mode(values['mode'])
        if args.mode is None:
            args.mode = restored_mode(args.state_path, args.default_mode)
        from .panel import restore
        restore(args,values)
        for key,value in values.items():
            if getattr(args,key) is None:
                setattr(args,key,value)
        source_name(args.source)
        if not args.player.strip():
            raise ValueError('player cannot be empty')
        if args.mode not in CHOICES or args.palette not in PALETTES:
            raise ValueError('unknown mode or palette (see --help)')
        if not -750 <= args.offset <= 750:
            raise ValueError('offset must be between -750 and 750 ms')
    except (OSError,ValueError) as error:
        parser.error(f'{path}: {error}')
    return args

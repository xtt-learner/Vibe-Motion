"""Asset paths usable from ordinary Python and Blender's embedded Python."""
import os
from pathlib import Path, PureWindowsPath


def resolve_asset_path(relative_path: str) -> Path:
    """Resolve an assets-relative name under VIBE_ASSETS_DIR or repo/assets."""
    name = relative_path.replace('\\', '/')
    if name.startswith('/') or Path(name).is_absolute() or PureWindowsPath(name).drive or '..' in Path(name).parts:
        raise ValueError('Asset name must be a relative path inside the assets directory')
    root = Path(os.environ.get('VIBE_ASSETS_DIR') or Path(__file__).resolve().parents[2] / 'assets')
    # Do not resolve symlinks: Drive mounts intentionally live outside the repo.
    return root.absolute() / name


def is_asset_path(path: Path, root: Path) -> bool:
    """Allow the two explicitly mounted asset categories through Drive symlinks."""
    resolved = path.resolve()
    return any(resolved.is_relative_to(base.resolve()) for base in (root, root / '3d', root / 'hdri'))


def is_episode_dependency(path: Path, episode_root: Path) -> bool:
    """Allow a declared dependency in this episode's explicit Drive asset mount."""
    resolved = path.resolve()
    if resolved.is_relative_to(episode_root.resolve()):
        return True
    external = os.environ.get('VIBE_EPISODE_ASSETS_DIR')
    return bool(external and resolved.is_relative_to((Path(external) / episode_root.name).resolve()))

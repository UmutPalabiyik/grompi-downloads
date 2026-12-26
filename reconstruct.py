from pathlib import Path
import hashlib
import plistlib
import struct
import subprocess
import zlib

def records(data):
    start = data.rindex(b'<?xml')
    meta = plistlib.loads(data[start:data.index(b'</plist>', start) + 8])
    volumes = [b for b in meta['resource-fork']['blkx'] if 'Apple_HFS' in b['Name']]
    assert len(volumes) == 1
    return list(struct.iter_unpack('>IIQQQQ', volumes[0]['Data'][204:]))

def unpack(original, target):
    with open(target, 'xb') as disk:
        for kind, _, pos, n, start, size in records(original):
            if kind == 0xffffffff: break
            block = original[start:start+size]
            if kind == 2: block = bytes(n*512)
            elif kind == 0x80000005: block = zlib.decompress(block)
            else: assert kind == 1
            assert len(block) == n*512 and disk.tell() == pos*512
            disk.write(block)

def apply(base, patch, output, window=28):
    subprocess.run(['zstd', '--long='+str(window), '-d', '--patch-from='+base, patch, '-o', output], check=True)

def restore_disk():
    original = Path('previous.dmg').read_bytes()
    assert hashlib.sha256(original).hexdigest() == 'ea31b2fa6e2b1ff41145f35d7e7004edc8eb0ed4a19d417e939fb3acf788d5d3'
    unpack(original, 'previous.hfs')
    apply('previous.hfs', 'macdiff.zst', 'new.hfs', 29)
    suffix = Path('tail.dat').read_bytes()
    with open('Grompi-0.1.47-mac-arm64.dmg','xb') as dmg, open('new.hfs','rb') as disk:
        dmg.write(Path('head.dat').read_bytes())
        for kind, _, pos, n, start, size in records(suffix):
            if kind == 0xffffffff: break
            disk.seek(pos * 512)
            data = disk.read(n * 512)
            assert dmg.tell() == start and len(data) == n * 512
            if kind == 2: data = b''
            elif kind == 0x80000005: data = zlib.compress(data, 9)
            else: assert kind == 1
            assert len(data) == size, pos
            dmg.write(data)
        dmg.write(suffix)

if __name__ == '__main__':
    assert hashlib.sha256(Path('previous.exe').read_bytes()).hexdigest() == '0d7f9c9050197ae7e54f3080373b503c64577b752865c73ed3aa55c4ca6f62e3'
    apply('previous.exe','setup.zst','Grompi-Setup-0.1.47.exe')
    apply('Grompi-Setup-0.1.47.exe','portable.zst','Grompi-Portable-0.1.47.exe')
    restore_disk()

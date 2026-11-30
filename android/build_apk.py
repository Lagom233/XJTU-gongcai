"""Build the offline materials guide APK from its existing HTML and app icon."""

import base64
import ctypes
import json
import re
from datetime import datetime, timezone
from hashlib import sha1, sha256
from pathlib import Path
from struct import pack, unpack_from
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.x509.oid import NameOID

from dex import GITHUB_REPOSITORY, build_dex


HERE = Path(__file__).resolve().parent
WORK = HERE.parent
SOURCE = WORK.parent / '机械工程材料四章交互复习.html'
SITE = WORK if (WORK / 'index.html').exists() else WORK / 'materials-publish-current/github-pages'
ICON = SITE / 'icons/materials-192.png'
GITHUB_PAGE = SITE / 'index.html'
PACKAGE = 'org.lagom.materialsreview'
LABEL = '材料研习册'
VERSION = '1.1.0'
VERSION_CODE = 2
ICON_PATH = 'res/drawable/icon.png'
ICON_ID = 0x7f010000
MIN_SDK = 26
TARGET_SDK = 34
ANDROID_NS = 'http://schemas.android.com/apk/res/android'
NONE = 0xffffffff


def integers(*values):
    return pack('<' + 'I' * len(values), *values)


def chunk(kind, header, payload):
    return pack('<HHI', kind, 8 + len(header), 8 + len(header) + len(payload)) + header + payload


def length8(value):
    if value < 128:
        return bytes([value])
    return bytes([128 | value >> 8, value & 255])


def string_pool(strings):
    data, offsets = bytearray(), []
    for string in strings:
        raw = string.encode('utf-8')
        offsets.append(len(data))
        data += length8(len(string.encode('utf-16-le')) // 2) + length8(len(raw)) + raw + b'\0'
    data += bytes((-len(data)) % 4)
    return chunk(1, integers(len(strings), 0, 0x100, 28 + 4 * len(strings), 0), integers(*offsets) + data)


def manifest():
    # Public framework attribute IDs are kept in the same order as the string pool.
    android_attributes = {
        'theme': 0x01010000, 'label': 0x01010001, 'icon': 0x01010002,
        'name': 0x01010003, 'exported': 0x01010010, 'minSdkVersion': 0x0101020c,
        'versionCode': 0x0101021b, 'versionName': 0x0101021c,
        'targetSdkVersion': 0x01010270, 'allowBackup': 0x01010280,
        'hardwareAccelerated': 0x010102d3, 'usesCleartextTraffic': 0x010104ec,
    }
    names = list(android_attributes)
    body = bytearray()

    def index(value):
        if value not in names:
            names.append(value)
        return names.index(value)

    def node(kind, payload):
        body.extend(chunk(kind, integers(1, NONE), payload))

    def start(tag, attributes=()):
        packed = bytearray()
        for key, value in sorted(attributes, key=lambda item: android_attributes.get(item[0], 0)):
            ns = index(ANDROID_NS) if key in android_attributes else NONE
            raw = index(value) if isinstance(value, str) else NONE
            typ, data = (3, raw) if isinstance(value, str) else value
            packed += integers(ns, index(key), raw) + pack('<HBBI', 8, 0, typ, data)
        node(0x102, integers(NONE, index(tag)) + pack('<6H', 20, 20, len(attributes), 0, 0, 0) + packed)

    def end(tag):
        node(0x103, integers(NONE, index(tag)))

    node(0x100, integers(index('android'), index(ANDROID_NS)))
    start('manifest', [('package', PACKAGE), ('versionCode', (0x10, VERSION_CODE)), ('versionName', VERSION)])
    start('uses-sdk', [('minSdkVersion', (0x10, MIN_SDK)), ('targetSdkVersion', (0x10, TARGET_SDK))])
    end('uses-sdk')
    # WebView checks this permission before offering HTTPS requests to LocalContent.
    start('uses-permission', [('name', 'android.permission.INTERNET')])
    end('uses-permission')
    start('application', [('theme', (1, 0x01030241)), ('icon', (1, ICON_ID)), ('label', LABEL),
                          ('allowBackup', (0x12, 0)), ('hardwareAccelerated', (0x12, NONE)),
                          ('usesCleartextTraffic', (0x12, 0))])
    start('activity', [('name', PACKAGE + '.MainActivity'), ('exported', (0x12, NONE))])
    start('intent-filter')
    start('action', [('name', 'android.intent.action.MAIN')])
    end('action')
    start('category', [('name', 'android.intent.category.LAUNCHER')])
    end('category')
    end('intent-filter')
    end('activity')
    end('application')
    end('manifest')
    node(0x101, integers(index('android'), index(ANDROID_NS)))
    return chunk(3, b'', string_pool(names) + chunk(0x180, b'', integers(*android_attributes.values())) + body)


def resources():
    key_strings = string_pool(['icon'])
    type_strings = string_pool(['drawable'])
    type_spec = chunk(0x202, pack('<BBHI', 1, 0, 0, 1), integers(0))
    config = integers(64) + bytes(60)
    entry = pack('<HHI', 8, 0, 0) + pack('<HBBI', 8, 0, 3, 0)
    type_chunk = chunk(0x201, pack('<BBHII', 1, 0, 0, 1, 24 + len(config)) + config, integers(0) + entry)
    package_name = PACKAGE.encode('utf-16-le').ljust(256, b'\0')
    header = integers(0x7f) + package_name + integers(288, 1, 288 + len(type_strings), 1, 0)
    package_chunk = chunk(0x200, header, type_strings + key_strings + type_spec + type_chunk)
    return chunk(2, integers(1), string_pool([ICON_PATH]) + package_chunk)


class DataBlob(ctypes.Structure):
    _fields_ = [('length', ctypes.c_uint32), ('data', ctypes.c_void_p)]


def protect_key(data, decrypt=False):
    raw = ctypes.create_string_buffer(data)
    incoming = DataBlob(len(data), ctypes.cast(raw, ctypes.c_void_p))
    outgoing = DataBlob()
    crypt = ctypes.windll.crypt32
    operation = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    operation.argtypes = [ctypes.POINTER(DataBlob), ctypes.c_void_p, ctypes.c_void_p,
                          ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(DataBlob)]
    if not operation(ctypes.byref(incoming), None, None, None, None, 1, ctypes.byref(outgoing)):
        raise ctypes.WinError()
    free = ctypes.windll.kernel32.LocalFree
    free.argtypes = [ctypes.c_void_p]
    free.restype = ctypes.c_void_p
    try:
        return ctypes.string_at(outgoing.data, outgoing.length)
    finally:
        free(outgoing.data)


def signing_identity():
    key_path = HERE / 'signing-key.dpapi'
    cert_path = HERE / 'signing-cert.der'
    if key_path.exists() or cert_path.exists():
        key = serialization.load_der_private_key(protect_key(key_path.read_bytes(), decrypt=True), password=None)
        cert = cert_path.read_bytes()
        assert x509.load_der_x509_certificate(cert).public_key().public_numbers() == key.public_key().public_numbers()
        return key, cert
    key = rsa.generate_private_key(65537, 2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'Materials Review')])
    certificate = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                   .public_key(key.public_key()).serial_number(x509.random_serial_number())
                   .not_valid_before(datetime(2025, 1, 1, tzinfo=timezone.utc))
                   .not_valid_after(datetime(2055, 1, 1, tzinfo=timezone.utc))
                   .sign(key, hashes.SHA256()))
    key_bytes = key.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
                                 serialization.NoEncryption())
    cert = certificate.public_bytes(serialization.Encoding.DER)
    key_path.write_bytes(protect_key(key_bytes))
    cert_path.write_bytes(cert)
    return key, cert


def git_blob(data):
    return sha1(f'blob {len(data)}\0'.encode() + data).hexdigest()


def baseline_html():
    if SOURCE.exists():
        return SOURCE.read_text(encoding='utf-8').replace('\r', '')
    source = GITHUB_PAGE.read_text(encoding='utf-8').replace('\r', '')
    images = {}
    for name in json.loads((SITE / 'offline-assets.json').read_text(encoding='utf-8')):
        if not re.fullmatch(r'figures/[A-Za-z0-9_.-]+\.(?:webp|png|jpe?g)', name):
            raise ValueError('Invalid offline figure path')
        mime = 'image/' + ('jpeg' if name.endswith(('.jpg', '.jpeg')) else name.rsplit('.', 1)[1])
        images[name] = 'data:' + mime + ';base64,' + base64.b64encode((SITE / name).read_bytes()).decode()
    return re.sub(r'(<script type="application/json" id="files">)[\s\S]*?(</script>)',
                  lambda m: m[1] + json.dumps(images, separators=(',', ':')) + m[2], source, count=1)


def app_html():
    source = baseline_html()
    github_bytes = GITHUB_PAGE.read_bytes()
    github = github_bytes.decode('utf-8')
    json_blocks = r'<script type="application/json" id="([^" ]+)">([\s\S]*?)</script>'
    local_data = dict(re.findall(json_blocks, source))
    published_data = dict(re.findall(json_blocks, github))
    images = json.loads(local_data.pop('files'))
    published_data.pop('files')
    if {k: json.loads(v) for k, v in local_data.items()} != {k: json.loads(v) for k, v in published_data.items()}:
        raise ValueError('Bundled and published study content differ. Synchronize the baseline first.')
    baseline = {
        'indexSha': git_blob(github_bytes),
        'figureShas': {name: git_blob(base64.b64decode(value.split(',', 1)[1], validate=True))
                       for name, value in images.items()},
    }
    baseline_markup = '<script type="application/json" id="app-update-baseline">' + json.dumps(baseline, separators=(',', ':')) + '</script>'
    button = '<button class="icon-btn app-update-button" id="app-update-open" type="button" aria-label="GitHub 内容更新">更新</button>'
    dialog = '''<dialog id="app-update-panel" aria-labelledby="app-update-title">
      <div class="app-update-content">
        <h2 id="app-update-title">复习内容更新</h2>
        <p id="app-update-version"></p>
        <p id="app-update-status" role="status">联网后可从 GitHub 下载新版复习资料。</p>
        <div class="app-update-actions">
          <button class="btn primary" type="button" id="app-update-check">检查并下载</button>
          <button class="btn" type="button" id="app-update-close">关闭</button>
        </div>
      </div>
    </dialog>'''
    style = '''<style>
      .mast-tools .app-update-button { width:auto; min-width:2.6rem; padding:0 .45rem; white-space:nowrap; }
      #app-update-panel { width:min(30rem,calc(100% - 2rem)); max-width:none; }
      .app-update-content { padding:1.35rem; }
      .app-update-content h2 { margin:0 0 .65rem; }
      .app-update-actions { display:flex; flex-wrap:wrap; gap:.55rem; }
    </style>'''
    source = source.replace('</head>', style + '\n</head>', 1)
    source = source.replace('      <button class="icon-btn" id="theme-toggle"', button + '\n      <button class="icon-btn" id="theme-toggle"', 1)
    start = '<script>(function siteApp(){'
    before, rest = source.split(start, 1)
    site, after = rest.rsplit('})();\n</script>', 1)
    site = site.replace('const readJson=id=>JSON.parse(document.getElementById(id).textContent);',
                        'const readJson=id=>updatedData[id] ?? JSON.parse(document.getElementById(id).textContent);', 1)
    updater = (HERE / 'github-updater.js').read_text(encoding='utf-8')
    source = (before + dialog + '\n' + baseline_markup + '\n<script>' + updater + '</script>\n'
              + '<script>window.startMaterialsApp(function siteApp(updatedData){' + site + '});\n</script>' + after)
    scripts = re.findall(r'<script>([\s\S]*?)</script>', source)
    assert len(scripts) == 3
    script_hashes = ' '.join("'sha256-" + base64.b64encode(sha256(text.encode()).digest()).decode() + "'" for text in scripts)
    policy = ('<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
              f'img-src data:; script-src {script_hashes}; style-src \'unsafe-inline\'; '
              f'connect-src https://api.github.com/repos/{GITHUB_REPOSITORY}/ '
              f'https://raw.githubusercontent.com/{GITHUB_REPOSITORY}/; '
              'base-uri \'none\'; form-action \'none\'">')
    return source.replace('<head>', '<head>' + policy, 1).encode('utf-8')


def write_unsigned(path):
    offline_html = app_html()
    files = [('AndroidManifest.xml', manifest()), ('resources.arsc', resources()),
             ('classes.dex', build_dex(PACKAGE)), (ICON_PATH, ICON.read_bytes()),
             ('assets/index.html', offline_html)]
    with ZipFile(path, 'w', allowZip64=False) as apk:
        for name, data in files:
            entry = ZipInfo(name, (2026, 11, 29, 0, 0, 0))
            if name == 'resources.arsc':
                entry.compress_type = ZIP_STORED
                data_offset = apk.fp.tell() + 30 + len(name)
                if data_offset % 4:
                    pad = (-data_offset - 6) % 4
                    entry.extra = pack('<HHH', 0xd935, pad + 2, 4) + bytes(pad)
            else:
                entry.compress_type = ZIP_DEFLATED
            apk.writestr(entry, data)


def content_digest(*sections):
    max_chunk = 1024 * 1024
    digests = []
    for part in sections:
        for offset in range(0, len(part), max_chunk):
            piece = part[offset:offset + max_chunk]
            digests.append(sha256(b'\xa5' + integers(len(piece)) + piece).digest())
    return sha256(b'\x5a' + integers(len(digests)) + b''.join(digests)).digest()


def length_prefix(data):
    return integers(len(data)) + data


def sign(unsigned_path, destination):
    key, certificate = signing_identity()
    data = unsigned_path.read_bytes()
    assert data[-22:-18] == b'PK\x05\x06' and data[-2:] == b'\0\0'
    directory_offset = unpack_from('<I', data, len(data) - 6)[0]
    directory = data[directory_offset:-22]
    footer = data[-22:]
    digest = content_digest(data[:directory_offset], directory, footer)
    algorithm = integers(0x0103)
    signed_data = (length_prefix(length_prefix(algorithm + length_prefix(digest)))
                   + length_prefix(length_prefix(certificate)) + length_prefix(b''))
    signature = key.sign(signed_data, padding.PKCS1v15(), hashes.SHA256())
    public_key = key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    signer = (length_prefix(signed_data) + length_prefix(length_prefix(algorithm + length_prefix(signature)))
              + length_prefix(public_key))
    pair_data = integers(0x7109871a) + length_prefix(length_prefix(signer))
    pair = pack('<Q', len(pair_data)) + pair_data
    block_size = pack('<Q', len(pair) + 24)
    block = block_size + pair + block_size + b'APK Sig Block 42'
    footer = footer[:16] + integers(directory_offset + len(block)) + footer[20:]
    destination.write_bytes(data[:directory_offset] + block + directory + footer)


if __name__ == '__main__':
    unsigned_apk = HERE / 'unsigned.apk'
    apk = HERE / ('Materials-Review-' + VERSION + '.apk')
    write_unsigned(unsigned_apk)
    sign(unsigned_apk, apk)
    print(f'{apk.name}: {apk.stat().st_size:,} bytes')

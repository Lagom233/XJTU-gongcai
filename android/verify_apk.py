"""Read a finished APK and independently check its signature and payload."""

import base64
import json
import re
from hashlib import sha1, sha256
from pathlib import Path
from struct import unpack_from
from zipfile import ZIP_STORED, ZipFile
from zlib import adler32

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from build_apk import baseline_html as read_baseline_html


HERE = Path(__file__).resolve().parent
APK = HERE / 'Materials-Review-1.1.0.apk'
SOURCE = HERE.parent.parent / '机械工程材料四章交互复习.html'


def uint(data, offset):
    return unpack_from('<I', data, offset)[0]


def sequence(data):
    off = 0
    while off < len(data):
        size = uint(data, off)
        end = off + 4 + size
        assert end <= len(data)
        yield data[off + 4:end]
        off = end


def verify_signature(data):
    eocd = data[-22:]
    assert eocd[:4] == b'PK\x05\x06'
    directory_start = uint(eocd, 16)
    assert data[directory_start:directory_start + 4] == b'PK\x01\x02'
    assert data[directory_start - 16:directory_start] == b'APK Sig Block 42'
    block_size = unpack_from('<Q', data, directory_start - 24)[0]
    block_start = directory_start - block_size - 8
    assert unpack_from('<Q', data, block_start)[0] == block_size
    pair_size = unpack_from('<Q', data, block_start + 8)[0]
    assert block_start + 16 + pair_size == directory_start - 24
    assert uint(data, block_start + 16) == 0x7109871a
    value, = sequence(data[block_start + 20:directory_start - 24])
    signer, = sequence(value)
    signed, signatures, public_key = sequence(signer)
    sig_record, = sequence(signatures)
    assert uint(sig_record, 0) == 0x0103
    signature, = sequence(sig_record[4:])
    digests, certs, attributes = sequence(signed)
    assert attributes == b''
    digest_record, = sequence(digests)
    assert uint(digest_record, 0) == uint(sig_record, 0)
    expected_digest, = sequence(digest_record[4:])
    cert_bytes, = sequence(certs)
    cert = x509.load_der_x509_certificate(cert_bytes)
    key = cert.public_key()
    assert public_key == key.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    key.verify(signature, signed, padding.PKCS1v15(), hashes.SHA256())
    parts = (data[:block_start], data[directory_start:-22], eocd[:16] + block_start.to_bytes(4, 'little') + eocd[20:])
    chunks = [part[i:i + 1048576] for part in parts for i in range(0, len(part), 1048576)]
    verify = sha256(b'\x5a' + len(chunks).to_bytes(4, 'little'))
    for chunk in chunks:
        inner = sha256(b'\xa5' + len(chunk).to_bytes(4, 'little'))
        inner.update(chunk)
        verify.update(inner.digest())
    assert verify.digest() == expected_digest
    print('APK Signature Scheme v2: RSA signature and content digest match')
    print('Certificate SHA-256:', sha256(cert_bytes).hexdigest())


def verify_manifest(xml):
    assert unpack_from('<HHI', xml) == (3, 8, len(xml))
    at = 8
    elements = []
    tags = []
    while at < len(xml):
        typ, header, size = unpack_from('<HHI', xml, at)
        assert size >= header and size % 4 == 0
        if typ == 1:
            count, _, flags, data_start = unpack_from('<4I', xml, at + 8)
            assert flags == 0x100
            strings = []
            for i in range(count):
                cursor = at + data_start + uint(xml, at + header + i * 4)
                chars, length = xml[cursor:cursor + 2]
                assert chars < 128 and length < 128 and xml[cursor + 2 + length] == 0
                strings.append(xml[cursor + 2:cursor + 2 + length].decode('utf-8'))
        elif typ == 0x180:
            resource_ids = [uint(xml, i) for i in range(at + header, at + size, 4)]
        elif typ == 0x102:
            _, idx, attr_start, length, count = unpack_from('<IIHHH', xml, at + header)
            attrs = {}
            ids = []
            for i in range(count):
                ns, name, raw, value_size, _, value_type, data = unpack_from('<IIIHBBI', xml, at + header + attr_start + i * length)
                assert value_size == 8
                attrs[strings[name]] = strings[data] if value_type == 3 else data
                if ns != 0xffffffff:
                    assert strings[ns] == 'http://schemas.android.com/apk/res/android'
                    ids.append(resource_ids[name])
            assert ids == sorted(ids)
            tags.append(strings[idx])
            elements.append((strings[idx], attrs))
        elif typ == 0x103:
            assert tags.pop() == strings[uint(xml, at + header + 4)]
        at += size
    assert not tags and at == len(xml)
    manifest_data = dict(elements)
    assert manifest_data['manifest'] == {'package': 'org.lagom.materialsreview', 'versionCode': 2, 'versionName': '1.1.0'}
    assert manifest_data['uses-sdk'] == {'minSdkVersion': 26, 'targetSdkVersion': 34}
    assert manifest_data['application']['label'] == '材料研习册'
    assert manifest_data['application']['icon'] == 0x7f010000
    assert manifest_data['activity']['name'] == 'org.lagom.materialsreview.MainActivity'
    assert manifest_data['activity']['exported'] == 0xffffffff
    assert manifest_data['action']['name'] == 'android.intent.action.MAIN'
    assert manifest_data['category']['name'] == 'android.intent.category.LAUNCHER'
    assert [attrs['name'] for tag, attrs in elements if tag == 'uses-permission'] == ['android.permission.INTERNET']
    print('Manifest: launcher Activity exported, Android 8.0+, one normal WebView permission')


def verify_dex(data):
    assert data[:8] == b'dex\n035\0'
    assert len(data) == uint(data, 32) and uint(data, 36) == 112
    assert sha1(data[32:]).digest() == data[12:32]
    assert adler32(data[12:]) == uint(data, 8)
    string_count, string_offset, type_count, type_offset = unpack_from('<4I', data, 56)
    strings = []
    for i in range(string_count):
        at = uint(data, string_offset + 4 * i)
        end = data.index(0, at + 1)
        assert end - at - 1 == data[at]
        strings.append(data[at + 1:end].decode('ascii'))
    assert strings == sorted(set(strings))
    types = [strings[uint(data, type_offset + 4 * i)] for i in range(type_count)]
    count, class_offset = unpack_from('<2I', data, 96)
    entries = [unpack_from('<8I', data, class_offset + 32 * i) for i in range(count)]
    assert [(types[c[0]], types[c[2]]) for c in entries] == [
        ('Lorg/lagom/materialsreview/LocalContent;', 'Landroid/webkit/WebViewClient;'),
        ('Lorg/lagom/materialsreview/MainActivity;', 'Landroid/app/Activity;'),
    ]
    assert {'setDomStorageEnabled', 'shouldInterceptRequest', 'https://appassets.androidplatform.net/index.html'} <= set(strings)
    map_offset = uint(data, 52)
    items = [unpack_from('<HHII', data, map_offset + 4 + 12 * i) for i in range(uint(data, map_offset))]
    assert len({kind for kind, _, _, _ in items}) == len(items)
    assert [m[3] for m in items] == sorted(set(m[3] for m in items))
    for kind, _, count, offset in items:
        if kind != 0x2001:
            continue
        assert count == 6
        for _ in range(count):
            registers, incoming, outgoing, tries, debug_info, code_size = unpack_from('<4H2I', data, offset)
            assert registers >= incoming and outgoing <= registers and not (tries or debug_info)
            code = unpack_from('<' + 'H' * code_size, data, offset + 16)
            index, branches, boundaries = 0, [], set()
            while index < code_size:
                boundaries.add(index)
                opcode = code[index] & 255
                if opcode in (0x6e, 0x6f, 0x70, 0x72):
                    assert code[index + 1] < uint(data, 88)
                    index += 3
                elif opcode in (0x1a, 0x22, 0x29, 0x38, 0x54, 0x5b):
                    if opcode in (0x29, 0x38):
                        delta = code[index + 1]
                        branches.append(index + (delta if delta < 32768 else delta - 65536))
                    index += 2
                else:
                    assert opcode in (0x0a, 0x0c, 0x0e, 0x11, 0x12)
                    index += 1
            assert index == code_size and set(branches) <= boundaries
            offset = (offset + 16 + code_size * 2 + 3) & ~3
    print('DEX: checksum, class table, instruction references and branch layout pass')


def verify_content(html_bytes):
    html = html_bytes.decode('utf-8')
    baseline_html = read_baseline_html()
    pattern = r'<script type="application/json" id="([^" ]+)">([\s\S]*?)</script>'
    data = dict(re.findall(pattern, html))
    baseline = json.loads(data.pop('app-update-baseline'))
    assert data == dict(re.findall(pattern, baseline_html))
    policy = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', html).group(1)
    assert 'script-src' in policy and 'unsafe-inline' not in policy.split('script-src')[1].split(';')[0]
    assert 'connect-src https://api.github.com/repos/Lagom233/XJTU-gongcai/ https://raw.githubusercontent.com/Lagom233/XJTU-gongcai/;' in policy
    scripts = re.findall(r'<script>([\s\S]*?)</script>', html)
    assert len(scripts) == 3
    for payload in scripts:
        checksum = base64.b64encode(sha256(payload.encode()).digest()).decode()
        assert f"'sha256-{checksum}'" in policy
    figure = r'figures/[\w.-]+\.(?:webp|png|jpg|jpeg|svg)'
    references = set(re.findall(figure, html))
    embedded = set(re.findall(r'"(' + figure + r')"\s*:\s*"data:image/', html))
    assert len(references) == 353 and references == embedded == set(baseline['figureShas'])
    assert not re.search(r'<script\s+[^>]*\bsrc=', html)
    for text in ('全八章', '课堂知识库', '历年真题', '全站搜索', '陶瓷材料与粉末冶金'):
        assert text in html
    print('HTML: baseline content and 353 figures confirmed; GitHub update and script policy included')


if __name__ == '__main__':
    data = APK.read_bytes()
    verify_signature(data)
    with ZipFile(APK) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist()) == {'AndroidManifest.xml', 'classes.dex', 'resources.arsc', 'res/drawable/icon.png', 'assets/index.html'}
        info = archive.getinfo('resources.arsc')
        filename_len, extra_len = unpack_from('<2H', data, info.header_offset + 26)
        assert info.compress_type == ZIP_STORED and (info.header_offset + 30 + filename_len + extra_len) % 4 == 0
        resource = archive.read(info)
        assert unpack_from('<HHII', resource) == (2, 12, len(resource), 1)
        assert b'res/drawable/icon.png' in resource and archive.read('res/drawable/icon.png').startswith(b'\x89PNG\r\n\x1a\n')
        verify_manifest(archive.read('AndroidManifest.xml'))
        verify_dex(archive.read('classes.dex'))
        verify_content(archive.read('assets/index.html'))
    print('APK SHA-256:', sha256(data).hexdigest())

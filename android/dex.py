"""Emit the small Android Activity and WebView client without an Android SDK."""

from collections import defaultdict
from hashlib import sha1
from struct import pack
from zlib import adler32


def uleb(value):
    result = bytearray()
    while value >= 128:
        result.append((value & 127) | 128)
        value >>= 7
    result.append(value)
    return result


ACTIVITY = 'Landroid/app/Activity;'
BUNDLE = 'Landroid/os/Bundle;'
CONTEXT = 'Landroid/content/Context;'
ASSETS = 'Landroid/content/res/AssetManager;'
VIEW = 'Landroid/view/View;'
WEB = 'Landroid/webkit/WebView;'
CLIENT = 'Landroid/webkit/WebViewClient;'
CHROME = 'Landroid/webkit/WebChromeClient;'
SETTINGS = 'Landroid/webkit/WebSettings;'
REQUEST = 'Landroid/webkit/WebResourceRequest;'
RESPONSE = 'Landroid/webkit/WebResourceResponse;'
URI = 'Landroid/net/Uri;'
STRING = 'Ljava/lang/String;'
OBJECT = 'Ljava/lang/Object;'
STREAM = 'Ljava/io/InputStream;'
HOST = 'lagom233.github.io'
SITE_PREFIX = '/XJTU-gongcai/'
ENTRY = 'https://' + HOST + SITE_PREFIX + 'index.html'
GITHUB_REPOSITORY = 'Lagom233/XJTU-gongcai'


def method(owner, name, result='V', *parameters):
    return owner, name, result, parameters


def app_classes(package):
    main = 'L' + package.replace('.', '/') + '/MainActivity;'
    local = 'L' + package.replace('.', '/') + '/LocalContent;'
    web_field = (main, 'webView', WEB)
    asset_field = (local, 'assets', ASSETS)

    def call(kind, owner, name, registers, result='V', *parameters):
        return 'invoke', kind, method(owner, name, result, *parameters), registers

    return [
        (main, ACTIVITY, [web_field], [
            ('<init>', 'V', (), 0x10001, 1, [
                call('direct', ACTIVITY, '<init>', [0]), ('return_void',),
            ]),
            ('onCreate', 'V', (BUNDLE,), 0x4, 7, [
                call('super', ACTIVITY, 'onCreate', [5, 6], 'V', BUNDLE),
                ('new', 0, WEB), call('direct', WEB, '<init>', [0, 5], 'V', CONTEXT),
                ('put', 0, 5, web_field),
                call('virtual', WEB, 'getSettings', [0], SETTINGS), ('object', 1),
                ('const', 2, 1),
                call('virtual', SETTINGS, 'setJavaScriptEnabled', [1, 2], 'V', 'Z'),
                call('virtual', SETTINGS, 'setDomStorageEnabled', [1, 2], 'V', 'Z'),
                ('const', 2, 0),
                call('virtual', SETTINGS, 'setAllowFileAccess', [1, 2], 'V', 'Z'),
                call('virtual', SETTINGS, 'setAllowContentAccess', [1, 2], 'V', 'Z'),
                call('virtual', ACTIVITY, 'getAssets', [5], ASSETS), ('object', 3),
                ('new', 1, local), call('direct', local, '<init>', [1, 3], 'V', ASSETS),
                call('virtual', WEB, 'setWebViewClient', [0, 1], 'V', CLIENT),
                ('new', 1, CHROME), call('direct', CHROME, '<init>', [1]),
                call('virtual', WEB, 'setWebChromeClient', [0, 1], 'V', CHROME),
                call('virtual', ACTIVITY, 'setContentView', [5, 0], 'V', VIEW),
                ('string', 3, ENTRY), ('if_zero', 6, 'load'),
                ('string', 4, 'current_url'),
                call('virtual', BUNDLE, 'getString', [6, 4, 3], STRING, STRING, STRING),
                ('object', 3),
                ('label', 'load'), call('virtual', WEB, 'loadUrl', [0, 3], 'V', STRING),
                ('return_void',),
            ]),
            ('onBackPressed', 'V', (), 0x1, 3, [
                ('get', 0, 2, web_field),
                call('virtual', WEB, 'canGoBack', [0], 'Z'), ('result', 1),
                ('if_zero', 1, 'finish'), call('virtual', WEB, 'goBack', [0]),
                ('return_void',), ('label', 'finish'),
                call('super', ACTIVITY, 'onBackPressed', [2]), ('return_void',),
            ]),
            ('onSaveInstanceState', 'V', (BUNDLE,), 0x4, 5, [
                call('super', ACTIVITY, 'onSaveInstanceState', [3, 4], 'V', BUNDLE),
                ('get', 0, 3, web_field),
                call('virtual', WEB, 'getUrl', [0], STRING), ('object', 1),
                ('if_zero', 1, 'done'), ('string', 2, 'current_url'),
                call('virtual', BUNDLE, 'putString', [4, 2, 1], 'V', STRING, STRING),
                ('label', 'done'), ('return_void',),
            ]),
        ]),
        (local, CLIENT, [asset_field], [
            ('<init>', 'V', (ASSETS,), 0x10001, 2, [
                call('direct', CLIENT, '<init>', [0]), ('put', 1, 0, asset_field),
                ('return_void',),
            ]),
            ('shouldInterceptRequest', RESPONSE, (WEB, REQUEST), 0x1, 9, [
                call('interface', REQUEST, 'getUrl', [8], URI), ('object', 0),
                call('virtual', URI, 'getScheme', [0], STRING), ('object', 1),
                ('string', 2, 'https'),
                call('virtual', STRING, 'equals', [2, 1], 'Z', OBJECT), ('result', 3),
                ('if_zero', 3, 'other_scheme'),
                call('virtual', URI, 'getHost', [0], STRING), ('object', 1),
                ('string', 2, HOST),
                call('virtual', STRING, 'equals', [2, 1], 'Z', OBJECT), ('result', 3),
                ('if_zero', 3, 'github_api'),
                call('virtual', URI, 'getPath', [0], STRING), ('object', 1),
                ('string', 2, SITE_PREFIX + 'index.html'),
                call('virtual', STRING, 'equals', [2, 1], 'Z', OBJECT), ('result', 3),
                ('if_zero', 3, 'github_pages'),
                ('get', 0, 6, asset_field), ('string', 1, 'index.html'),
                ('const', 2, 2),
                call('virtual', ASSETS, 'open', [0, 1, 2], STREAM, STRING, 'I'),
                ('object', 4),
                ('new', 0, RESPONSE), ('string', 1, 'text/html'), ('string', 2, 'UTF-8'),
                call('direct', RESPONSE, '<init>', [0, 1, 2, 4], 'V', STRING, STRING, STREAM),
                ('return_object', 0),
                ('label', 'github_api'), ('string', 2, 'api.github.com'),
                call('virtual', STRING, 'equals', [2, 1], 'Z', OBJECT), ('result', 3),
                ('if_zero', 3, 'github_raw'),
                ('string', 2, '/repos/' + GITHUB_REPOSITORY + '/'),
                ('goto', 'github_path'),
                ('label', 'github_raw'), ('string', 2, 'raw.githubusercontent.com'),
                call('virtual', STRING, 'equals', [2, 1], 'Z', OBJECT), ('result', 3),
                ('if_zero', 3, 'github_pages'),
                ('string', 2, '/' + GITHUB_REPOSITORY + '/'),
                ('label', 'github_path'),
                call('virtual', URI, 'getPath', [0], STRING), ('object', 1),
                ('if_zero', 1, 'empty'),
                call('virtual', STRING, 'startsWith', [1, 2], 'Z', STRING), ('result', 3),
                ('if_zero', 3, 'empty'), ('goto', 'builtin'),
                ('label', 'github_pages'), ('string', 2, HOST),
                call('virtual', STRING, 'equals', [2, 1], 'Z', OBJECT), ('result', 3),
                ('if_zero', 3, 'empty'), ('string', 2, SITE_PREFIX), ('goto', 'github_path'),
                ('label', 'other_scheme'), ('string', 2, 'http'),
                call('virtual', STRING, 'equals', [2, 1], 'Z', OBJECT), ('result', 3),
                ('if_zero', 3, 'builtin'),
                ('label', 'empty'), ('new', 0, RESPONSE),
                ('string', 1, 'text/plain'), ('string', 2, 'UTF-8'), ('const', 4, 0),
                call('direct', RESPONSE, '<init>', [0, 1, 2, 4], 'V', STRING, STRING, STREAM),
                ('return_object', 0),
                ('label', 'builtin'), ('const', 0, 0), ('return_object', 0),
            ]),
        ]),
    ]


def assemble(ops, registers, incoming, strings, types, methods, fields):
    units, labels, branches = [], {}, []
    outgoing = 0
    call_opcodes = {'virtual': 0x6e, 'super': 0x6f, 'direct': 0x70, 'interface': 0x72}
    single = {'result': 0x0a, 'object': 0x0c, 'return_object': 0x11}
    for op, *args in ops:
        if op == 'label':
            labels[args[0]] = len(units)
        elif op == 'invoke':
            kind, ref, regs = args
            outgoing = max(outgoing, len(regs))
            assert len(regs) <= 5 and all(0 <= r < min(registers, 16) for r in regs)
            c, d, e, f, g = (regs + [0] * 5)[:5]
            units.extend([call_opcodes[kind] | len(regs) << 12 | g << 8, methods[ref],
                          c | d << 4 | e << 8 | f << 12])
        elif op in single:
            units.append(single[op] | args[0] << 8)
        elif op == 'return_void':
            units.append(0x0e)
        elif op == 'const':
            reg, value = args
            assert 0 <= value < 8
            units.append(0x12 | reg << 8 | value << 12)
        elif op == 'string':
            reg, value = args
            units.extend([0x1a | reg << 8, strings[value]])
        elif op == 'new':
            reg, value = args
            units.extend([0x22 | reg << 8, types[value]])
        elif op in ('get', 'put'):
            a, b, value = args
            units.extend([(0x54 if op == 'get' else 0x5b) | a << 8 | b << 12, fields[value]])
        elif op == 'if_zero':
            reg, label = args
            branches.append((len(units), label))
            units.extend([0x38 | reg << 8, 0])
        elif op == 'goto':
            branches.append((len(units), args[0]))
            units.extend([0x29, 0])
        else:
            raise ValueError(op)
    for start, label in branches:
        units[start + 1] = (labels[label] - start) & 0xffff
    return pack('<4H2I', registers, incoming, outgoing, 0, 0, len(units)) + pack('<' + 'H' * len(units), *units)


def build_dex(package):
    classes = app_classes(package)
    type_set, method_set, field_set, string_set = set(), set(), set(), set()
    for cls, parent, fields, definitions in classes:
        type_set.update((cls, parent))
        field_set.update(fields)
        for name, result, params, _, _, ops in definitions:
            method_set.add(method(cls, name, result, *params))
            for op, *args in ops:
                if op == 'invoke':
                    method_set.add(args[1])
                elif op == 'string':
                    string_set.add(args[1])
                elif op == 'new':
                    type_set.add(args[1])
    def shorty(result, parameters):
        return ''.join('L' if t.startswith(('L', '[')) else t for t in (result, *parameters))

    for owner, name, typ in field_set:
        type_set.update((owner, typ))
        string_set.add(name)
    for owner, name, result, parameters in method_set:
        type_set.update((owner, result, *parameters))
        string_set.update((name, shorty(result, parameters)))
    strings = {s: i for i, s in enumerate(sorted(type_set | string_set))}
    types = {t: i for i, t in enumerate(sorted(type_set, key=strings.get))}
    proto_key = lambda p: (types[p[0]], tuple(types[t] for t in p[1]))
    protos = {p: i for i, p in enumerate(sorted({m[2:] for m in method_set}, key=proto_key))}
    method_key = lambda m: (types[m[0]], strings[m[1]], protos[m[2:]])
    methods = {m: i for i, m in enumerate(sorted(method_set, key=method_key))}
    field_key = lambda f: (types[f[0]], strings[f[1]], types[f[2]])
    fields = {f: i for i, f in enumerate(sorted(field_set, key=field_key))}
    classes.sort(key=lambda c: types[c[0]])

    buffer = bytearray(112)
    sections = {0: [1, 0]}

    def section_offset(kind, count, size):
        start = len(buffer)
        sections[kind] = [count, start]
        buffer.extend(bytes(size * count))
        return start

    string_ids = section_offset(1, len(strings), 4)
    type_ids = section_offset(2, len(types), 4)
    proto_ids = section_offset(3, len(protos), 12)
    field_ids = section_offset(4, len(fields), 8)
    method_ids = section_offset(5, len(methods), 8)
    class_defs = section_offset(6, len(classes), 32)
    data_start = len(buffer)

    def align():
        buffer.extend(bytes((-len(buffer)) % 4))

    def data_item(kind, payload, aligned=False):
        if aligned:
            align()
        start = len(buffer)
        sections.setdefault(kind, [0, start])[0] += 1
        buffer.extend(payload)
        return start

    def table(offset, fmt, *args):
        payload = pack(fmt, *args)
        buffer[offset:offset + len(payload)] = payload

    for value, index in strings.items():
        string_data = data_item(0x2002, uleb(len(value)) + value.encode('ascii') + b'\0')
        table(string_ids + index * 4, '<I', string_data)
    for typ, index in types.items():
        table(type_ids + index * 4, '<I', strings[typ])
    parameter_offsets = {}
    for (result, parameters), index in protos.items():
        if parameters and parameters not in parameter_offsets:
            items = pack('<I' + 'H' * len(parameters), len(parameters), *(types[t] for t in parameters))
            parameter_offsets[parameters] = data_item(0x1001, items, aligned=True)
        table(proto_ids + index * 12, '<3I', strings[shorty(result, parameters)], types[result], parameter_offsets.get(parameters, 0))
    for (owner, name, typ), index in fields.items():
        table(field_ids + index * 8, '<HHI', types[owner], types[typ], strings[name])
    for (owner, name, result, params), index in methods.items():
        table(method_ids + index * 8, '<HHI', types[owner], protos[result, params], strings[name])

    class_methods = defaultdict(list)
    for cls, _, _, definitions in classes:
        for name, result, params, access, registers, instructions in definitions:
            code = assemble(instructions, registers, 1 + len(params), strings, types, methods, fields)
            offset = data_item(0x2001, code, aligned=True)
            class_methods[cls].append((name == '<init>', methods[method(cls, name, result, *params)], access, offset))
    for class_index, (cls, super_cls, instance_fields, _) in enumerate(classes):
        definitions = class_methods[cls]
        direct = sorted((i, flags, off) for init, i, flags, off in definitions if init)
        virtual = sorted((i, flags, off) for init, i, flags, off in definitions if not init)
        data = bytearray((0, len(instance_fields), len(direct), len(virtual)))
        previous = 0
        for index in sorted(fields[f] for f in instance_fields):
            data += uleb(index - previous) + uleb(0x2)
            previous = index
        for group in (direct, virtual):
            previous = 0
            for index, flags, offset in group:
                data += uleb(index - previous) + uleb(flags) + uleb(offset)
                previous = index
        class_data = data_item(0x2000, data)
        table(class_defs + class_index * 32, '<8I', types[cls], 0x1, types[super_cls], 0, 0xffffffff, 0, class_data, 0)

    align()
    map_offset = len(buffer)
    sections[0x1000] = [1, map_offset]
    buffer += pack('<I', len(sections))
    for kind, (count, offset) in sorted(sections.items(), key=lambda entry: entry[1][1]):
        buffer += pack('<HHII', kind, 0, count, offset)
    buffer[0:8] = b'dex\n035\0'
    table(32, '<8I', len(buffer), 112, 0x12345678, 0, 0, map_offset, *sections[1])
    for kind in range(2, 7):
        table(56 + (kind - 1) * 8, '<2I', *sections[kind])
    table(104, '<2I', len(buffer) - data_start, data_start)
    buffer[12:32] = sha1(buffer[32:]).digest()
    table(8, '<I', adler32(buffer[12:]))
    return buffer

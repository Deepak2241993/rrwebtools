import json

from xml.dom import Node
from defusedxml.minidom import parseString


MAX_XML_SIZE = 1024 * 1024
MAX_JSON_SIZE = 5 * 1024 * 1024
MAX_DEPTH = 100
MAX_ELEMENTS = 20000


def convert_xml_to_json(
    xml_text,
    indent=4,
    minify=False
):

    original_size = len(xml_text.encode('utf-8'))

    if not xml_text.strip():

        raise ValueError('XML input is required')

    if original_size > MAX_XML_SIZE:

        raise ValueError('Maximum XML size is 1 MB')

    stats = {
        'elements': 0,
        'attributes': 0,
        'arrays': 0,
        'max_depth': 0
    }

    def convert_element(element, depth=1):

        if depth > MAX_DEPTH:

            raise ValueError(
                'XML nesting exceeds 100 levels'
            )

        stats['elements'] += 1

        if stats['elements'] > MAX_ELEMENTS:

            raise ValueError(
                'Maximum 20,000 elements allowed'
            )

        stats['max_depth'] = max(
            stats['max_depth'],
            depth
        )

        result = {}

        # Convert XML attributes

        for i in range(element.attributes.length):

            attribute = element.attributes.item(i)

            result['@' + attribute.name] = (
                attribute.value
            )

            stats['attributes'] += 1

        # Convert child elements

        text_parts = []

        for child in element.childNodes:

            if child.nodeType == Node.ELEMENT_NODE:

                name = child.tagName

                value = convert_element(
                    child,
                    depth + 1
                )

                if name in result:

                    if not isinstance(
                        result[name], list
                    ):

                        result[name] = [
                            result[name]
                        ]

                        stats['arrays'] += 1

                    result[name].append(value)

                else:

                    result[name] = value

            elif child.nodeType in (
                Node.TEXT_NODE,
                Node.CDATA_SECTION_NODE
            ):

                text_parts.append(child.data)

        text = ''.join(text_parts).strip()

        # Simple text element

        if not result:

            return text if text else None

        # Element with attributes or children

        if text:

            result['#text'] = text

        return result

    # Secure XML parsing

    document = parseString(
        xml_text,
        forbid_dtd=True,
        forbid_entities=True,
        forbid_external=True
    )

    try:

        root = document.documentElement

        data = {
            root.tagName: convert_element(root)
        }

        root_name = root.tagName

    finally:

        document.unlink()

    # Generate JSON

    if minify:

        output = json.dumps(
            data,
            ensure_ascii=False,
            separators=(',', ':')
        )

    else:

        output = json.dumps(
            data,
            ensure_ascii=False,
            indent=indent
        )

    output_size = len(
        output.encode('utf-8')
    )

    if output_size > MAX_JSON_SIZE:

        raise ValueError(
            'JSON output exceeds 5 MB'
        )

    return {
        'valid': True,
        'root_element': root_name,
        'output': output,
        'original_size': original_size,
        'output_size': output_size,
        'size_difference':
            original_size - output_size,
        'stats': stats
    }
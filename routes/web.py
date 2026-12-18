from flask import Blueprint, render_template  # pyright: ignore[reportMissingImports]
from flask import current_app
web = Blueprint('web', __name__)

@web.route('/')
def home():
    return render_template('frontendview/index.html')


@web.route('/about')
def about():
    return render_template('frontendview/about.html')


@web.route('/services')
def services():
    return render_template('frontendview/services.html')


@web.route('/portfolio')
def portfolio():
    return render_template('frontendview/portfolio.html')

@web.route('/tools')
def tools():
    return render_template('frontendview/tools.html')

@web.route('/contact')
def contact():
    return render_template('frontendview/contact.html')


@web.route('/securitycheck')
def securitycheck():
    return render_template('frontendview/securitycheck.html')


@web.route('/sslcheck')
def sslcheck():
    return render_template('frontendview/sslcheck.html')

@web.route('/dnslookup')
def dnslookup():

    return render_template(
        'frontendview/dnslookup.html'
    )

@web.route('/domainexpiry')
def domainexpiry():

    return render_template(
        'frontendview/domainexpiry.html'
    )

@web.route('/httpsredirect')
def httpsredirect():

    return render_template(
        'frontendview/httpsredirect.html'
    )

@web.route('/cookiesecurity')
def cookiesecurity():

    return render_template(
        'frontendview/cookiesecurity.html'
    )

@web.route('/wordpresssecurity')
def wordpresssecurity():

    return render_template(
        'frontendview/wordpresssecurity.html'
    )

@web.route('/securityaudit')
def securityaudit():

    return render_template(
        'frontendview/securityaudit.html'
    )

@web.route('/metatag')
def metatag():

    return render_template(
        'frontendview/metatag.html'
    )

@web.route('/headingchecker')
def headingchecker():

    return render_template(
        'frontendview/headingchecker.html'
    )

@web.route('/brokenlink')
def brokenlink():

    return render_template(
        'frontendview/brokenlink.html'
    )


@web.route('/sitemapgenerator')
def sitemapgenerator():

    return render_template(
        'frontendview/sitemapgenerator.html'
    )

@web.route('/robotschecker')
def robotschecker():

    return render_template(
        'frontendview/robotschecker.html'
    )

@web.route('/imagealtchecker')
def imagealtchecker():

    return render_template(

        'frontendview/imagealtchecker.html'

    )

@web.route('/opengraphchecker')
def opengraphchecker():

    return render_template(
        'frontendview/opengraphchecker.html'
    )

@web.route('/seoaudit')
def seoaudit():

    return render_template(
        'frontendview/seoaudit.html'
    )

@web.route('/jsonformatter')
def jsonformatter():

    return render_template(
        'frontendview/developer/jsonformatter.html'
    )

@web.route('/xmltojson')
def xmltojson():

    return render_template(
        'frontendview/developer/xmltojson.html'
    )

@web.route('/base64converter')
def base64converter():

    return render_template(
        'frontendview/developer/base64converter.html'
    )

@web.route('/passwordgenerator')
def passwordgenerator():

    return render_template(
        'frontendview/developer/passwordgenerator.html'
    )

@web.route('/hashgenerator')
def hashgenerator():

    return render_template(
        'frontendview/developer/hashgenerator.html'
    )

@web.route('/qrcodegenerator')
def qrcodegenerator():

    return render_template(
        'frontendview/developer/qrcodegenerator.html'
    )

@web.route('/apitester')
def apitester():

    return render_template(
        'frontendview/developer/apitester.html'
    )

# For Pdf Related Tools Start 
@web.route('/pdfimagetools')
def pdfimagetools():

    available_endpoints = set(
        current_app.view_functions.keys()
    )

    return render_template(
        'frontendview/pdfimage/pdfimagetools.html',
        available_endpoints=available_endpoints
    )

@web.route('/pdfmerge')
def pdfmerge():
    return render_template(
        'frontendview/pdfimage/pdfmerge.html'
    )

# New PDF and image tools. Each tool uses the shared, self-contained workspace.
def pdfimage_tool(tool_slug):
    tool_titles = {
        'pdfsplit': 'Split PDF', 'pdfcompress': 'Compress PDF',
        'pdftoimage': 'PDF to Image', 'imagetopdf': 'Image to PDF',
        'pdftoword': 'PDF to Word', 'wordtopdf': 'Word to PDF',
        'imagecompress': 'Image Compressor', 'imageresize': 'Image Resizer',
        'imagebackgroundremove': 'Background Remover',
        'pdfrotate': 'Rotate PDF', 'pdfremovepages': 'Remove PDF Pages',
        'pdforganize': 'Organize PDF', 'pdfprotect': 'Protect PDF',
        'pdfwatermark': 'PDF Watermark',
        'pdfpagenumber': 'Add Page Numbers', 'pdfeditor': 'PDF Editor',
        'pdfmetadata': 'PDF Metadata Viewer', 'pdftextextractor': 'PDF Text Extractor'
    }
    return render_template('frontendview/pdfimage/tool.html',
                           tool_slug=tool_slug, tool_title=tool_titles[tool_slug])


for _tool_slug in ('pdfsplit', 'pdfcompress', 'pdftoimage', 'imagetopdf',
                   'pdftoword', 'wordtopdf', 'imagecompress', 'imageresize',
                   'imagebackgroundremove', 'pdfrotate', 'pdfremovepages',
                   'pdforganize', 'pdfprotect', 'pdfwatermark',
                   'pdfpagenumber', 'pdfeditor', 'pdfmetadata', 'pdftextextractor'):
    web.add_url_rule('/' + _tool_slug, endpoint=_tool_slug,
                     view_func=pdfimage_tool, defaults={'tool_slug': _tool_slug})

from flask import Flask
from extensions import cors
import mimetypes

mimetypes.add_type('application/javascript', '.js')
mimetypes.add_type('application/javascript', '.mjs')

# Web Routes
from routes.web import web


# API Routes
from routes.api.websecurityapi import securitytool
from routes.api.seotoolapi import seotool
from routes.api.developertoolapi import developertool

# Advanced Broken Link Routes
import routes.api.brokenlink_routes
import routes.api.sitemap_routes
from routes.api.pdfimagetoolapi import pdfimagetool


app = Flask(__name__)

app.secret_key = 'rrwebdvelopment'


# CORS Configuration
cors.init_app(app, resources={
    r"/api/*": {
        "origins": ["http://localhost:3000"]
    }
})


# Register Web Routes
app.register_blueprint(web)


# Register Security API Routes
app.register_blueprint(
    securitytool,
    url_prefix='/api/v1/securitytool'
)

# Register SEO API Routes
app.register_blueprint(
    seotool,
    url_prefix='/api/v1/seotool'
)
# Register Developer Tool API Routes
app.register_blueprint(
    developertool,
    url_prefix='/api/v1/developertool'
)

# for pdf tools
app.register_blueprint(
    pdfimagetool,
    url_prefix='/api/v1/pdfimagetool'
)

if __name__ == "__main__":
    app.run(debug=True)
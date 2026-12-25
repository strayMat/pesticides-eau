project = "Pesticides dans l’eau"
author = "Matthieu Doutreligne"
release = "0.0.1"
language = "fr"

extensions = [
    "myst_parser",
    "sphinx_design",
]
source_suffix = {
    ".rst": "restructuredtext",
    ".md": "markdown",
}
master_doc = "index"
exclude_patterns = ["_build"]

html_theme = "pydata_sphinx_theme"
html_title = "Pesticides dans l’eau"
html_static_path = ["_static"]
html_css_files = ["custom.css"]
html_theme_options = {
    "github_url": "https://github.com/strayMat/pesticides-eau",
    "navbar_align": "left",
}

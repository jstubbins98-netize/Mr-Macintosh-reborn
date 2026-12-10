"""Build a standalone, Dock-less Mr. Macintosh.app with py2app.

    pip install py2app
    python setup.py py2app
    open dist/

The app is marked LSUIElement, so it lives only in the menu bar.
"""

from setuptools import setup

setup(
    name="MrMacintosh",
    app=["run.py"],
    packages=["mr_macintosh"],
    package_data={"mr_macintosh": ["assets/*.png", "assets/fonts/*.ttf"]},
    options={
        "py2app": {
            "argv_emulation": False,
            "resources": ["Manual.md"],
            "packages": ["mr_macintosh", "PIL"],
            "plist": {
                "CFBundleName": "Mr. Macintosh",
                "CFBundleDisplayName": "Mr. Macintosh",
                "CFBundleIdentifier": "com.example.mrmacintosh",
                "CFBundleShortVersionString": "1.0.0",
                "LSUIElement": True,
                "NSHumanReadableCopyright": "A tribute to a 1982 Easter egg.",
            },
        }
    },
    setup_requires=["py2app"],
)

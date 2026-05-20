from setuptools import setup, find_packages

setup(
    name="pingme-cli",
    version="1.0.0",
    packages=find_packages(),
    install_requires=[
        "click",
        "requests",
        "watchdog",
        "qrcode[pil]"
    ],
    entry_points={
        "console_scripts": [
            "pingme = pingme:cli"
        ]
    },
    py_modules=["pingme"],
    author="PingMe",
    description="Cross-Network Terminal Activity Notifier"
)

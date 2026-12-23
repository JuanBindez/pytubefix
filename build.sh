#!/bin/bash

set -e

VERSION=11
MINOR=5
PATCH=0
EXTRAVERSION=""
COMMIT="(#700 #701 #702)

Fixes: #595
Tested-by: Ustay-coder <80252149+Ustay-coder@users.noreply.github.com>

Fixes: #699
Tested-by: okazaky <97522767+okazaky@users.noreply.github.com>

Fixes: #655
Tested-by: Mark Colley <39366189+M-Colley@users.noreply.github.com>
"

BRANCH="main"

if [[ -z $PATCH ]]; then
    PATCH=""
else
    PATCH=".$PATCH"
fi

if [[ $EXTRAVERSION == *"-rc"* ]]; then
    FULL_VERSION="$VERSION.$MINOR$PATCH$EXTRAVERSION"
else

    if [[ -z $EXTRAVERSION ]]; then
        FULL_VERSION="$VERSION.$MINOR$PATCH"
    else
        FULL_VERSION="$VERSION.$MINOR$PATCH.$EXTRAVERSION"
    fi
fi

git add .
git commit -s -m "$FULL_VERSION $COMMIT"
git push -u origin $BRANCH
git tag v$FULL_VERSION
git push --tags

rm -fr build/
rm -fr dist/
rm -fr .eggs/
find . -name '*.egg-info' -exec rm -fr {} +
find . -name '*.egg' -exec rm -f {} +
find . -name '*.DS_Store' -exec rm -f {} +

find . -name '*.pyc' -exec rm -f {} +
find . -name '*.pyo' -exec rm -f {} +
find . -name '*~' -exec rm -f {} +
find . -name '__pycache__' -exec rm -fr {} +

pip install twine build
python -m build
twine upload dist/*

echo "Build $FULL_VERSION completed successfully!"

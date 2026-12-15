# Browser video component

The page embeds a bundle of selected exports from [Mediabunny 1.66.7](https://github.com/Vanilagy/mediabunny/tree/58f25e184a75d9a83406c5d2e5c20d385aee325f) by Vanilagy and contributors. The package source is unmodified. It is available at that revision and in the `src` folder of the [exact npm package](https://registry.npmjs.org/mediabunny/-/mediabunny-1.66.7.tgz) under [MPL-2.0](MPL-2.0.txt). The original license and source links also travel inside both offline pages. See [NOTICE](../NOTICE).

The project-owned [entry file](../src/media-entry.mjs) identifies the exports used for local MP4 demuxing, decoding, encoding and muxing. The compiler is a build dependency. The page contains the resulting JavaScript and does not install or fetch packages.

## Rebuild in a clean directory

Run from `minute/vendor/` using Node and npm. This places generated and downloaded files in a new temporary directory. Compare the result before changing any checked files.

```sh
here="$PWD"
scratch=$(mktemp -d)
cd "$scratch"
cp "$here/../src/media-entry.mjs" entry.mjs
npm install --no-audit --no-fund --ignore-scripts --registry=https://registry.npmjs.org --save-exact mediabunny@1.66.7 esbuild@0.28.2
./node_modules/.bin/esbuild entry.mjs --bundle --format=iife --global-name=MinuteMedia --platform=browser --target=es2022 --charset=ascii --legal-comments=inline --minify --outfile=media.js
cmp media.js "$here/mediabunny.js"
cmp node_modules/mediabunny/LICENSE "$here/MPL-2.0.txt"
cd "$here"
```

Mediabunny tarball integrity (SHA-512, base64)
```text
5/3j+YXAq0/SfF8jkaCNC9GMoukCGe/hPZxlzGYDubp275Tn3SE8OqfvcESXc5eWCEMBISYz8rSDXCUzfjEJiA==
```

Bundled `mediabunny.js` SHA-256
```text
5078744d806a3966dad9bc2051d6945756811b504e4cba62fc93a7fd64785487
```

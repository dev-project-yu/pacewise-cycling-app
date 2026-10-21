import {mkdir,readFile,writeFile,cp,rm} from 'node:fs/promises';
import {build} from 'esbuild';
const release=process.argv.includes('--release');
// Only generated assets are replaced. All source remains in static/.
await rm('www',{recursive:true,force:true});await mkdir('www/static',{recursive:true});
await cp('static','www/static',{recursive:true});
let html=await readFile('static/index.html','utf8');
html=html.replace('<script src="/static/translations.js','<script src="/static/native.js"></script><script src="/static/translations.js');
await writeFile('www/index.html',html);
// The installed shell must render without external font/CDN connections.
const styles=await readFile('www/static/styles.css','utf8');
await writeFile('www/static/styles.css',styles.replace(/^@import[^;]+;\s*/gm,''));
await build({entryPoints:['mobile/native-entry.js'],outfile:'www/static/native.js',bundle:true,format:'iife',target:'chrome108',define:{ALLOW_DEVELOPMENT_HTTP:JSON.stringify(!release)},minify:release});
await writeFile('www/build-info.json',JSON.stringify({mode:release?'release':'debug',allowHttp:!release},null,2));
console.log(`Built shared frontend for Android (${release?'HTTPS release':'LAN HTTP debug'}).`);

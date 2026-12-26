import fs from 'node:fs';
import {pathToFileURL} from 'node:url';
const base=pathToFileURL(process.argv[2]+'/');
const {G2P}=await import(new URL('g2p.js',base));
const g=new G2P(JSON.parse(fs.readFileSync(new URL('dict.json',base))));
console.log(JSON.stringify(JSON.parse(fs.readFileSync(0,'utf8')).map(x=>g.convert(x))));

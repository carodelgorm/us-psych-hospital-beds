// Write docs/data/state-paths.json: SVG paths for each state from us-atlas (Census boundaries, Albers USA).
// Run once with: npm i us-atlas@3 topojson-client@3 d3-geo@3 && node code/make_state_paths.mjs
import fs from 'fs';
import {feature} from 'topojson-client';
import {geoPath} from 'd3-geo';
const topo = JSON.parse(fs.readFileSync('node_modules/us-atlas/states-albers-10m.json'));
const fips = {"01":"AL","02":"AK","04":"AZ","05":"AR","06":"CA","08":"CO","09":"CT","10":"DE","11":"DC","12":"FL","13":"GA","15":"HI","16":"ID","17":"IL","18":"IN","19":"IA","20":"KS","21":"KY","22":"LA","23":"ME","24":"MD","25":"MA","26":"MI","27":"MN","28":"MS","29":"MO","30":"MT","31":"NE","32":"NV","33":"NH","34":"NJ","35":"NM","36":"NY","37":"NC","38":"ND","39":"OH","40":"OK","41":"OR","42":"PA","44":"RI","45":"SC","46":"SD","47":"TN","48":"TX","49":"UT","50":"VT","51":"VA","53":"WA","54":"WV","55":"WI","56":"WY","72":"PR"};
const path = geoPath().digits(1);
const out = {};
for (const f of feature(topo, topo.objects.states).features) {
  const s = fips[f.id]; if (s) out[s] = path(f);
}
console.log(Object.keys(out).length, JSON.stringify(out).length);
fs.writeFileSync(new URL('../docs/data/state-paths.json', import.meta.url), JSON.stringify(out));

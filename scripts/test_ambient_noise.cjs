const test=require('node:test'),assert=require('node:assert/strict');
const {noiseDecision}=require('../app/static/ambient-audio/noise-policy.js');
test('quiet check never exposes detected labels, sensitive audio classes, or scores',()=>{
 assert.equal(noiseDecision([{categoryName:'Speech',score:.91}],.09),'speech');
 assert.equal(noiseDecision([{categoryName:'White noise',score:.85}],.08),'noise');
 assert.equal(noiseDecision([{categoryName:'Silence',score:.95}],.001),'quiet');
 assert.equal(noiseDecision([{categoryName:'Crying, sobbing',score:.99}],.05),'uncertain');
 assert.equal(noiseDecision([{categoryName:'Noise',score:.99},{categoryName:'Speech',score:.8}],.09),'speech');
 assert.equal(noiseDecision([{categoryName:'Noise',score:NaN}],.05),'uncertain');
});

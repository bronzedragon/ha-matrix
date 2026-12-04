const {test}=require("node:test");
const assert=require("node:assert/strict");
const vm=require("node:vm");
const fs=require("node:fs");
let Card;
vm.runInNewContext(fs.readFileSync("custom_components/matrix_display/frontend/matrix-adaptive-preview-card.js","utf8"),{
  HTMLElement:class{}, customElements:{get:()=>undefined,define:(_,c)=>{Card=c;}},window:{}
});
function context(){
  const calls=[];
  return {calls,fillStyle:"",fillRect(...a){calls.push(["rect",this.fillStyle,...a]);},
    beginPath(){},arc(...a){calls.push(["arc",...a]);},fill(){calls.push(["fill",this.fillStyle]);}};
}
test("20 x 20 Peek dots preserve RGB and use centred circular geometry",()=>{
  const ctx=context(),pixels=Array(400).fill("000000");pixels[1]="ff0000";
  Card.prototype._drawDots.call({_config:{}},ctx,pixels,20,20,16);
  const arcs=ctx.calls.filter(c=>c[0]==="arc");
  assert.equal(arcs.length,400);
  assert.deepEqual(ctx.calls[0],["rect","#202020",0,0,320,320]);
  assert.deepEqual(arcs[0].slice(1,3),[8,8]);
  assert.deepEqual(arcs[399].slice(1,3),[312,312]);
  assert.ok(Math.abs(arcs[0][3]-6.56)<0.00001);
  assert.deepEqual(ctx.calls.filter(c=>c[0]==="fill").slice(0,2),[["fill","#000000"],["fill","#ff0000"]]);
});
test("custom dot size and background apply",()=>{
  const ctx=context();
  Card.prototype._drawDots.call({_config:{pixel_size:0.5,pixel_background:"#333333"}},ctx,["ffffff"],1,1,16);
  assert.equal(ctx.calls[0][1],"#333333");
  assert.equal(ctx.calls[1][3],4);
});
test("square grid defaults to dark five-pixel boundaries",()=>{
  const ctx=context();
  Card.prototype._drawGrid.call({_config:{}},ctx,2,2,16);
  assert.deepEqual(ctx.calls,[["rect","#202020",13.5,0,5,32],["rect","#202020",0,13.5,32,5]]);
});

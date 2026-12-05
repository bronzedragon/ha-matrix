/* Native custom element; no Lit dependency or direct controller access. */
class MatrixAdaptivePreviewCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode:"open"});
    this._generation=0;
    this._unsub=null;
    this._timer=null;
    this._signature="";
    this._live=false;
    this._busy=false;
    this._retryAt=0;
    this._controls=null;
    this._controlsBusy=false;
    this._controlsGeneration=0;
    this._controlRetryAt=0;
    this._actionBusy=false;
    this._drawGeneration=0;
  }
  setConfig(config) {
    if (!config || !config.entity || !config.playback_state) throw new Error("entity and playback_state are required");
    this._stop();
    this._config=Object.assign({fps:15,show_controls:true,pixel_shape:"circle",pixel_size:0.82,pixel_background:"#202020",show_grid:true,grid_width:5,grid_color:"#202020"},config);
    this._controls=null;this._controlsBusy=false;this._controlsGeneration++;this._controlRetryAt=0;
    this._signature="";
    this._mount();
    if (this.isConnected) this._sync();
  }
  set hass(value) {
    this._hass=value;
    if (this.isConnected && this._config) {this._sync();this._updateControls();}
  }
  connectedCallback() {
    if (!this._timer) this._timer=setInterval(()=>{this._sync();this._updateControls();},1000);
    this._sync();this._updateControls();
  }
  disconnectedCallback() {
    clearInterval(this._timer);
    this._timer=null;
    this._stop();
    this._signature="";
    this._controlsGeneration++;this._controlsBusy=false;this._controls=null;
  }
  getCardSize() { return this._config && this._config.show_controls===false ? 5 : 8; }
  _mount() {
    this.shadowRoot.innerHTML='<style>:host{display:block}ha-card{padding:16px}.head{font-size:18px;font-weight:500}.screen{position:relative;margin:12px auto;max-width:320px;aspect-ratio:1;background:#101214;border-radius:8px;overflow:hidden;display:flex;align-items:center;justify-content:center}canvas{width:100%;height:100%;object-fit:contain;image-rendering:pixelated} [hidden]{display:none!important}.status{color:var(--secondary-text-color);font-size:13px}.message{color:white;padding:12px;text-align:center;overflow-wrap:anywhere}.controls{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin-top:14px}.controls button,.toggles button{border:1px solid var(--divider-color,#777);border-radius:8px;background:var(--secondary-background-color);color:var(--primary-text-color);padding:10px 4px;min-height:44px;font:inherit;font-size:12px;cursor:pointer}.controls button:disabled,.toggles button:disabled{opacity:.45;cursor:default}.controls ha-icon{display:block;margin:auto auto 4px}.toggles{display:grid;gap:8px;margin-top:12px}.toggles button{text-align:left;padding:10px}.toggles button[aria-pressed="true"]{color:var(--primary-color);border-color:var(--primary-color)}.control-error{font-size:12px;color:var(--error-color,#c33);margin-top:8px}</style><ha-card><div class="head"></div><div class="screen"><canvas hidden role="img" aria-label="Matrix pixel preview"></canvas><div class="message"></div></div><div class="status" role="status"></div><div class="controls" hidden></div><div class="toggles" hidden></div><div class="control-error" role="status"></div></ha-card>';
    this.shadowRoot.querySelector(".head").textContent=this._config.name || "Matrix Display";
    this._mountControls();
  }

  _mountControls() {
    const groups=[[".controls",[["play","mdi:play","Play"],["play_playlist","mdi:playlist-play","Playlist"],["next_display_button","mdi:skip-next","Next"],["stop","mdi:stop","Stop"]]],[".toggles",[["renderer_enabled","mdi:shield-check","Renderer authorization"],["auto","mdi:calendar-clock","Automatic scheduling"],["resume_automatic","mdi:refresh","Resume automatic scheduling"]]]];
    for(const [selector,items] of groups){
      const group=this.shadowRoot.querySelector(selector);
      group.hidden=this._config.show_controls===false;
      for(const [key,icon,label] of items){
        const button=document.createElement("button");
        button.type="button";button.dataset.key=key;button.disabled=true;
        const glyph=document.createElement("ha-icon");glyph.setAttribute("icon",icon);
        const text=document.createElement("span");text.textContent=label;
        button.append(glyph,text);
        button.addEventListener("click",()=>this._controlAction(key));
        group.appendChild(button);
      }
    }
  }
  async _updateControls() {
    if(!this.isConnected || !this._config || !this._hass || this._config.show_controls===false)return;
    if(!this._controls && !this._controlsBusy && Date.now()>=this._controlRetryAt){
      this._controlsBusy=true;
      const generation=this._controlsGeneration;
      try{
        const controls=await this._hass.callWS({type:"matrix_display/controls",entity_id:this._config.entity});
        if(generation!==this._controlsGeneration || !this.isConnected)return;
        this._controls=controls;
        this.shadowRoot.querySelector(".control-error").textContent="";
      }catch(err){
        if(generation===this._controlsGeneration){
          this._controlRetryAt=Date.now()+5000;
          this.shadowRoot.querySelector(".control-error").textContent="Controls unavailable — retrying";
        }
      }finally{if(generation===this._controlsGeneration)this._controlsBusy=false;}
    }
    if(!this._controls || !this.isConnected)return;
    const states=this._hass.states;
    const auth=states[this._controls.renderer_enabled];
    for(const button of this.shadowRoot.querySelectorAll("button[data-key]")){
      const key=button.dataset.key,id=this._controls[key],state=states[id];
      button.hidden=!id;
      button.disabled=this._actionBusy || !state || state.state==="unavailable" || (state.state==="unknown" && !id.startsWith("button.")) || (["play","play_playlist"].includes(key)&&(!auth||auth.state!=="on"));
      if(id && id.startsWith("switch.")){
        const on=state&&state.state==="on";
        button.setAttribute("aria-pressed",String(Boolean(on)));
        button.querySelector("span").textContent=(key==="auto"?"Automatic scheduling":"Renderer authorization")+": "+(on?"On":"Off");
      }
    }
  }
  async _controlAction(key) {
    if(this._actionBusy || !this._controls || !this._hass)return;
    const id=this._controls[key],state=this._hass.states[id];
    if(!id || !state || state.state==="unavailable" || (state.state==="unknown" && !id.startsWith("button.")))return;
    const domain=id.split(".")[0];
    if(domain!=="button" && domain!=="switch")return;
    this._actionBusy=true;this._updateControls();
    try{
      await this._hass.callService(domain,domain==="button"?"press":state.state==="on"?"turn_off":"turn_on",{entity_id:id});
      this.shadowRoot.querySelector(".control-error").textContent="";
    }catch(err){
      this.shadowRoot.querySelector(".control-error").textContent=err.message||"Control failed";
    }finally{this._actionBusy=false;this._updateControls();}
  }
  _status(text) { this.shadowRoot.querySelector(".status").textContent=text; }
  _stop() {
    this._generation++;
    this._drawGeneration++;
    this._busy=false;
    if(this._unsub){const u=this._unsub;this._unsub=null;Promise.resolve(u()).catch(()=>{});}
    this._live=false;
  }
  async _sync() {
    if(!this.isConnected || !this._hass || !this._config || this._busy || Date.now()<this._retryAt) return;
    const c=this._config,h=this._hass;
    const state=h.states[c.playback_state];
    const selected=h.states[c.entity];
    if(!state || !selected || ["unavailable","unknown"].includes(state.state) || ["unavailable","unknown"].includes(selected.state)) {
      this._stop();this._signature="";this._status("Matrix unavailable");return;
    }
    const playing=state.state==="playing";
    const phaseRefresh=(!playing&&selected.state==="Lunar Phase")?"|"+Math.floor(Date.now()/60000):"";
    const signature=(playing?"live":"static")+"|"+selected.state+phaseRefresh;
    if(signature===this._signature) return;
    this._stop();this._signature=signature;this._busy=true;
    const generation=this._generation;
    try {
      const data=await h.callWS({type:"matrix_display/preview",entity_id:c.entity});
      if(generation!==this._generation || !this.isConnected)return;
      this._draw(data);
      if(playing) {
        this._status("Waiting for live pixels");
        const unsubscribe=await h.connection.subscribeMessage(frame=>{
          if(generation!==this._generation || !this.isConnected)return;
          if(frame.mode==="live"){this._draw(frame);this._live=true;}
          else {this._draw(data);this._status("Live unavailable — static preview"+(frame.reason?" · "+frame.reason:""));this._live=false;}
        },{type:"matrix_display/subscribe",entity_id:c.entity,fps:Math.max(1,Math.min(15,Math.round(Number(c.fps)||15)))});
        if(generation!==this._generation || !this.isConnected) await unsubscribe();
        else this._unsub=unsubscribe;
      }
    } catch(err) {
      if(generation===this._generation){this._signature="";this._retryAt=Date.now()+3000;this._status("Preview unavailable — retrying");}
    } finally {if(generation===this._generation)this._busy=false;}
  }
  _draw(data) {
    const generation=++this._drawGeneration;
    const canvas=this.shadowRoot.querySelector("canvas"),message=this.shadowRoot.querySelector(".message");
    const w=Number(data.width),h=Number(data.height);
    const valid=Number.isInteger(w)&&Number.isInteger(h)&&w>0&&h>0&&w*h<=16384;
    const label=(data.mode==="live"?"Live":"Preview")+" · "+(data.display||"")+" · "+w+" × "+h;
    const paint=(image)=>{
      if(generation!==this._drawGeneration || !this.isConnected)return;
      // Integer-sized logical cells keep boundaries aligned on Retina and standard displays.
      const scale=Math.max(1,Math.floor(320/Math.max(w,h)));
      const cw=w*scale,ch=h*scale;
      if(canvas.width!==cw)canvas.width=cw;
      if(canvas.height!==ch)canvas.height=ch;
      const ctx=canvas.getContext("2d");
      if(!ctx)return;
      ctx.imageSmoothingEnabled=false;
      if(this._config.pixel_shape==="square"){
        ctx.fillStyle="#000";ctx.fillRect(0,0,cw,ch);
        if(image)ctx.drawImage(image,0,0,cw,ch);
        else for(let i=0;i<data.pixels.length;i++){
          ctx.fillStyle="#"+data.pixels[i];
          ctx.fillRect((i%w)*scale,Math.floor(i/w)*scale,scale,scale);
        }
        this._drawGrid(ctx,w,h,scale);
      }else{
        let pixels=data.pixels;
        if(image){
          // Sample the centre of each logical pixel; do not magnify artwork into blobs.
          const sample=document.createElement("canvas");
          sample.width=w;sample.height=h;
          const sc=sample.getContext("2d");
          sc.imageSmoothingEnabled=false;
          sc.fillStyle="#000";sc.fillRect(0,0,w,h);
          sc.drawImage(image,0,0,w,h);
          const rgba=sc.getImageData(0,0,w,h).data;
          pixels=Array.from({length:w*h},(_,i)=>[rgba[4*i],rgba[4*i+1],rgba[4*i+2]].map(v=>v.toString(16).padStart(2,"0")).join(""));
        }
        this._drawDots(ctx,pixels,w,h,scale);
      }
      canvas.hidden=false;message.hidden=true;
    };
    if(valid&&data.png){
      const image=new Image();
      image.onload=()=>paint(image);
      image.onerror=()=>{
        if(generation!==this._drawGeneration||!this.isConnected)return;
        canvas.hidden=true;message.hidden=false;message.textContent="Artwork unavailable";
      };
      image.src="data:image/png;base64,"+data.png;
    }else if(valid&&Array.isArray(data.pixels)&&data.pixels.length===w*h){
      paint(null);
    }else{
      canvas.hidden=true;message.hidden=false;
      message.textContent=data.text||"Preview unavailable";
    }
    this._status(label);
  }
  _drawDots(ctx,pixels,w,h,scale) {
    // WLED Peek style: one circular LED at the centre of every logical cell.
    const requested=Number(this._config.pixel_size);
    const ratio=Math.min(1,Math.max(0.1,Number.isFinite(requested)?requested:0.82));
    ctx.fillStyle="#202020";
    if(typeof this._config.pixel_background==="string")ctx.fillStyle=this._config.pixel_background;
    ctx.fillRect(0,0,w*scale,h*scale);
    for(let i=0;i<w*h;i++){
      ctx.fillStyle="#"+pixels[i];
      ctx.beginPath();
      ctx.arc((i%w+0.5)*scale,(Math.floor(i/w)+0.5)*scale,ratio*scale/2,0,Math.PI*2);
      ctx.fill();
    }
  }
  _drawGrid(ctx,w,h,scale) {
    if(this._config.show_grid===false)return;
    const requested=Number(this._config.grid_width);
    const line=Math.min(scale/2,Math.max(0,Number.isFinite(requested)?requested:5));
    if(!line)return;
    ctx.fillStyle="#202020";
    if(typeof this._config.grid_color==="string")ctx.fillStyle=this._config.grid_color;
    for(let x=1;x<w;x++)ctx.fillRect(x*scale-line/2,0,line,h*scale);
    for(let y=1;y<h;y++)ctx.fillRect(0,y*scale-line/2,w*scale,line);
  }
}
if(!customElements.get("matrix-adaptive-preview-card")) customElements.define("matrix-adaptive-preview-card",MatrixAdaptivePreviewCard);
window.customCards=window.customCards||[];
if(!window.customCards.some(c=>c.type==="matrix-adaptive-preview-card"))window.customCards.push({type:"matrix-adaptive-preview-card",name:"Matrix Adaptive Preview",description:"Authenticated static and live Matrix Display preview"});

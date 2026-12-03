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
  }
  setConfig(config) {
    if (!config || !config.entity || !config.playback_state) throw new Error("entity and playback_state are required");
    this._stop();
    this._config=Object.assign({fps:15},config);
    this._signature="";
    this._mount();
    if (this.isConnected) this._sync();
  }
  set hass(value) {
    this._hass=value;
    if (this.isConnected && this._config) this._sync();
  }
  connectedCallback() {
    if (!this._timer) this._timer=setInterval(()=>this._sync(),1000);
    this._sync();
  }
  disconnectedCallback() {
    clearInterval(this._timer);
    this._timer=null;
    this._stop();
    this._signature="";
  }
  getCardSize() { return 5; }
  _mount() {
    this.shadowRoot.innerHTML='<style>:host{display:block}ha-card{padding:16px}.head{font-size:18px;font-weight:500}.screen{position:relative;margin:12px auto;max-width:320px;aspect-ratio:1;background:#101214;border-radius:8px;overflow:hidden;display:flex;align-items:center;justify-content:center}canvas,img{width:100%;height:100%;object-fit:contain;image-rendering:pixelated} [hidden]{display:none!important}.status{color:var(--secondary-text-color);font-size:13px}.message{color:white;padding:12px;text-align:center;overflow-wrap:anywhere}</style><ha-card><div class="head"></div><div class="screen"><canvas hidden></canvas><img hidden alt="Selected display preview"><div class="message"></div></div><div class="status" role="status"></div></ha-card>';
    this.shadowRoot.querySelector(".head").textContent=this._config.name || "Matrix Display";
  }
  _status(text) { this.shadowRoot.querySelector(".status").textContent=text; }
  _stop() {
    this._generation++;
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
    const signature=(playing?"live":"static")+"|"+selected.state;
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
          else {this._draw(data);this._status("Live unavailable — static preview");this._live=false;}
        },{type:"matrix_display/subscribe",entity_id:c.entity,fps:Math.max(1,Math.min(15,Math.round(Number(c.fps)||15)))});
        if(generation!==this._generation || !this.isConnected) await unsubscribe();
        else this._unsub=unsubscribe;
      }
    } catch(err) {
      if(generation===this._generation){this._signature="";this._retryAt=Date.now()+3000;this._status("Preview unavailable — retrying");}
    } finally {if(generation===this._generation)this._busy=false;}
  }
  _draw(data) {
    const canvas=this.shadowRoot.querySelector("canvas"),img=this.shadowRoot.querySelector("img"),message=this.shadowRoot.querySelector(".message");
    canvas.hidden=true;img.hidden=true;message.hidden=true;
    if(data.png){img.src="data:image/png;base64,"+data.png;img.hidden=false;}
    else if(Array.isArray(data.pixels)&&data.pixels.length===data.width*data.height){
      canvas.width=data.width;canvas.height=data.height;
      const ctx=canvas.getContext("2d");if(!ctx)return;
      for(let i=0;i<data.pixels.length;i++){
        ctx.fillStyle="#"+data.pixels[i];ctx.fillRect(i%data.width,Math.floor(i/data.width),1,1);
      }
      canvas.hidden=false;
    } else {message.textContent=data.text||"Preview unavailable";message.hidden=false;}
    this._status((data.mode==="live"?"Live":"Preview")+" · "+(data.display||"")+" · "+data.width+" × "+data.height);
  }
}
if(!customElements.get("matrix-adaptive-preview-card")) customElements.define("matrix-adaptive-preview-card",MatrixAdaptivePreviewCard);
window.customCards=window.customCards||[];
if(!window.customCards.some(c=>c.type==="matrix-adaptive-preview-card"))window.customCards.push({type:"matrix-adaptive-preview-card",name:"Matrix Adaptive Preview",description:"Authenticated static and live Matrix Display preview"});

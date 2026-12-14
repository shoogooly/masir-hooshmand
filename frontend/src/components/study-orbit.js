// Shared by the competition page and the offline Android WebView.
class StudyOrbit extends HTMLElement {
  connectedCallback() {
    const root = this.shadowRoot || this.attachShadow({mode:'open'})
    root.innerHTML = `<style>

*{box-sizing:border-box}:host{display:block;height:310px;overflow:hidden;border-radius:18px;margin:0;background:radial-gradient(ellipse,#f4fffc,#e8f3fc);color:#21526b;font-family:Tahoma,sans-serif}main{height:100%;position:relative;overflow:hidden}svg{width:100%;height:100%}path{fill:none;stroke:#a8cbdc;stroke-width:1}path:first-child{fill:#e2faf1;stroke:#80cebb}aside{position:absolute;inset:0;display:grid;align-content:center;justify-items:center;pointer-events:none;font-size:12px}strong{font-size:30px;color:#17795f}i{position:absolute;border-radius:100%;background:radial-gradient(circle at 30% 20%,white,#edfaffdc 38%,#b4dce4e0 78%,#faffff);border:1px solid #99c4d2;box-shadow:0 3px 8px #528b9b30;display:grid;place-items:center;font: bold 11px Tahoma,sans-serif;pointer-events:none}i span{max-width:92%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}

path:nth-child(2){stroke:#998bde}
path:nth-child(3){stroke:#68cbb0}
i{left:50%;top:50%;width:48px;height:48px;will-change:transform}
i span{min-width:0;max-width:90%;text-align:center;overflow-wrap:anywhere;white-space:normal;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
i.burst::after{content:'';position:absolute;inset:0;border:3px dotted #4ab89e;border-radius:50%;animation:pop .42s ease-out forwards}
@keyframes pop{to{transform:scale(1.7);opacity:0}}
aside{font-size:11px}
</style><main><svg viewBox="-160 -160 320 320" aria-hidden="true"></svg><aside><strong>…</strong>نفر در حال مطالعه</aside></main>`

    const scene=root.querySelector('main'),svg=root.querySelector('svg'),count=root.querySelector('strong');
    const tracks = new Map()
    for (const radius of [50, 82, 109, 135]) {
      const corners = Array.from({length:6}, (_, index) => {
        const angle = index * Math.PI / 3
        return [radius * Math.sin(angle), -radius * Math.cos(angle)]
      })
      // Begin each curve a quarter of the way along its two adjacent sides.
      const tangent = (vertex, neighbor) => vertex.map((v, axis) => .75*v + .25*neighbor[axis])
      const path = document.createElementNS(svg.namespaceURI, 'path')
      const segments = corners.map((vertex, index) => {
        const entry = tangent(vertex, corners[(index + 5) % 6])
        const exit = tangent(vertex, corners[(index + 1) % 6])
        return `${index === 0 ? 'M' : 'L'} ${entry} Q ${vertex} ${exit}`
      })
      path.setAttribute('d', segments.join(' ') + ' Z')
      svg.append(path)
      tracks.set(radius, {path, length:path.getTotalLength()})
    }
    const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)') ?? {matches:false}
    const lanes = [82,135,135,82,135,82,135,135]
    const phase = Math.random() * Math.PI * 2
    const slots = lanes.map((radius,index) => {
      const node = document.createElement('i')
      const label = document.createElement('span')
      node.append(label)
      scene.append(node)
      const lane = lanes.map((r,i) => r === radius ? i : -1).filter(i => i >= 0)
      return {node,label,radius,track:tracks.get(radius),angle:phase + 2*Math.PI*lane.indexOf(index)/lane.length,
              speed:radius === 82 ? .21 : -.145,offset:Math.random()*6,name:'',born:0}
    })
    let names = [], nextSwap = 0, last = 0, elapsed = 0, previousLane = 0
    function choose(pool){return pool[Math.floor(Math.random()*pool.length)]}
    function assign(slot,name){
      slot.name = name
      slot.label.textContent = name
      slot.label.style.fontSize = name.length > 10 ? '9px' : '11px'
      slot.node.style.display = name ? 'grid' : 'none'
      slot.node.classList.remove('burst')
      slot.born = performance.now()
      slot.leaving = 0
    }
    slots.forEach(slot => assign(slot,''))
    function waiting(){return names.filter(name => !slots.some(slot => slot.name === name))}
    this.updateOrbit = function(list){
      names = [...new Set(list.filter(name => typeof name === 'string' && name))]
      count.textContent = names.length.toLocaleString('fa-IR')
      for(const slot of slots) if(slot.name && !names.includes(slot.name)) assign(slot,'')
      const pool = waiting()
      for(const slot of slots){
        if(slot.name || !pool.length) continue
        const name = choose(pool)
        assign(slot,name)
        pool.splice(pool.indexOf(name),1)
      }
    }
    const frame = now => {
      const unit = Math.min(scene.clientWidth,scene.clientHeight)/320
      if(!reduced.matches) elapsed += Math.min((now-last)/1000,.1)
      last = now
      if(now > nextSwap && names.length > slots.length){
        const slot = choose(slots.filter(s => s.radius !== previousLane))
        previousLane = slot.radius
        slot.leaving = now
        if(!reduced.matches) slot.node.classList.add('burst')
        nextSwap = now + 3200
      }
      for(const slot of slots){
        if(!slot.name) continue
        if(slot.leaving && now-slot.leaving >= 420) assign(slot,choose(waiting()) || slot.name)
        const wave = Math.sin(elapsed*1.35 + slot.offset)
        const a = slot.angle + elapsed*slot.speed + .045*wave
        const turns = a / (2 * Math.PI)
        const {path, length} = slot.track
        const {x, y} = path.getPointAtLength((turns - Math.floor(turns)) * length)
        const size = reduced.matches ? 1 : (.94+.07*wave)*Math.min(1,(now-slot.born)/330)
        slot.node.style.opacity = slot.leaving && !reduced.matches ? Math.max(0,1-(now-slot.leaving)/420) : 1
        slot.node.style.transform = 'translate(-50%,-50%) translate('+x*unit+'px,'+y*unit+'px) scale('+Math.max(0,size*unit)+')'
      }
      this.animation = requestAnimationFrame(frame)
    }
    this.animation = requestAnimationFrame(frame)
    if (this.currentNames) this.updateOrbit(this.currentNames)
  }

  set usernames(names) {
    this.currentNames = names
    this.updateOrbit?.(names)
  }

  disconnectedCallback() {
    cancelAnimationFrame(this.animation)
  }
}
customElements.define('study-orbit', StudyOrbit)

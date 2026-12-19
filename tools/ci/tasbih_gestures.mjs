// Run from the repository root with node tools/ci/tasbih_gestures.mjs.
// Drives the shipped pointer handlers and real strand layout using a deterministic DOM stub.
// This is a regression test for counter logic. Device gestures and GPU tests are separate.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

const source=readFileSync(process.argv[2]||"app/src/main/assets/tasbih/scene.js","utf8");
const out=[];
for(const reducedMotion of [false,true]){
    const elements=new Map(),callbacks=new Map(),timer=new Map(),images=new WeakMap();
    let time=0,total=0,strikes=0,opens=0,goal=0,id=0,bead=null,imageCount=0;
    class Node {
        style={setProperty:()=>{}};dataset={};handlers={};
        addEventListener(key,fn){this.handlers[key]=fn}
        setPointerCapture(){}
        setAttribute(k,v){this[k]=v}
        removeAttribute(k){delete this[k]}
        getBBox(){return {width:80,height:30,y:-20}}
        getContext(){
            return new Proxy({
                canvas:this,
                createImageData:(w,h)=>({data:new Uint8ClampedArray(w*h*4)}),
                measureText:()=>({actualBoundingBoxAscent:22,actualBoundingBoxDescent:6}),
                drawImage:(sprite,left,top,w,h)=>{
                    if (sprite.width===96 && this===el("strand") && Math.abs(left+w/2-180)<.01){
                        bead=images.get(sprite);
                    }
                }
            },{get:(target,k)=>target[k]||(()=>{})});
        }
    }
    function el(name){if(!elements.has(name))elements.set(name,new Node());return elements.get(name)}
    const document={
        getElementById:el,documentElement:el("doc"),body:el("body"),hidden:false,
        addEventListener(k,f){this[k]=f},
        createElement(){const node=new Node();images.set(node,imageCount++);return node}
    };
    document.body.dataset.entry="waiting";
    const window={addEventListener(){},innerWidth:360,innerHeight:640,devicePixelRatio:2,
        AndroidTasbih:{
            tap(){window.tasbih.step(++total,goal)},
            strike(){strikes++},openSettings(){opens++}
        }
    };
    const animation=fn=>{callbacks.set(++id,fn);return id};
    const later=(fn,delay)=>{timer.set(++id,{fn,at:time+delay});return id};
    function advance(ms){
        time+=ms;
        for(const [key,item] of Array.from(timer.entries()))if(item.at<=time){timer.delete(key);item.fn()}
        for(const [key,fn] of Array.from(callbacks.entries())){callbacks.delete(key);fn(time)}
    }
    runInNewContext(source,{window,document,Image:Node,performance:{now:()=>time},
        requestAnimationFrame:animation,cancelAnimationFrame:key=>callbacks.delete(key),
        setTimeout:later,clearTimeout:key=>timer.delete(key)});
    const configure=()=>window.tasbih.configure({count:total,goal,arabic:"A",transcription:"B",
        translation:"C",lang:"ru",reducedMotion,tapLabel:"Tap",completedLabel:"Completed"});
    configure();
    advance(0);
    const ev=(type,x=0,y=0,pointerId=1)=>el("beads").handlers[type]({
        button:0,clientX:x,clientY:y,isPrimary:pointerId===1,pointerId});
    const down=()=>ev("pointerdown");
    const up=(x=0,y=0)=>ev("pointerup",x,y);
    const tap=()=>{down();up();el("beads").handlers.click({detail:1,pointerType:"touch"})};
    const visible=()=>Number(el("count").textContent);
    function stable(){
        advance(300);
        advance(650);
        assert.equal(visible(),goal&&total?(total-1)%goal+1:total);
        assert.equal(bead,total%4,"resting center bead matches the complete number of accepted steps");
    }
    for(let i=1;i<=1000;i++){
        tap();
        advance(17);
        assert.equal(total,i);
        assert.equal(visible(),i,"visible number reflects the current accepted input");
        assert.equal(strikes,i,"one sound request per input");
    }
    stable();
    advance(10000);stable();
    assert.equal(total,1000);
    assert.equal(strikes,1000);
    for(const action of ["pointercancel","lostpointercapture"]){down();ev(action);up()}
    down();ev("pointermove",1,95);up(0,0);
    down();up(145,48);
    down();up(0,-95);
    down();up(0,45);
    assert.equal(total,1000);
    down();advance(2000);assert.equal(total,1000);up();
    down();ev("pointerdown",70,80,2);ev("pointerup",70,80,2);up();up();
    down();up(0,46);
    el("beads").handlers.click({detail:0});
    assert.equal(total,1004);
    el("dial-control").handlers.click();el("phrase-control").handlers.click();
    assert.equal(opens,2);assert.equal(total,1004);
    stable();
    for(goal of [33,99,100]){
        total=0;configure();
        for(let i=1;i<=goal*2+1;i++){
            tap();
            assert.equal(visible(),(i-1)%goal+1);
            assert.equal(el("beads")["aria-label"].includes("Completed"),i%goal===0);
        }
        stable();
        document.hidden=true;document.visibilitychange();
        document.hidden=false;document.visibilitychange();
        assert.equal(visible(),1);
    }
    window.tasbih.updateCount(total=0,goal);
    stable();
    if(reducedMotion)assert.equal(callbacks.size,0);
    // CSS text dimensions measured at default scale and with Android text at 165%.
    // Exercise the non-ResizeObserver path and the same sizing rules used after rotation.
    for(const [w,h,cw,ch,gw,gh] of [
        [360,640,16,30,16,9], [320,560,23,43,23,13], [560,320,13,24,23,13],
        [560,320,37,23,28,13], [320,560,65,30,23,13]
    ]){
        Object.assign(el("count"),{offsetWidth:cw,offsetHeight:ch});
        Object.assign(el("goal"),{offsetWidth:gw,offsetHeight:gh});
        window.tasbih.setViewport(w*2,h*2);
        configure();
        const d=parseFloat(el("dial").style.width);
        const scale=parseFloat(el("digits").style.transform?.slice(6))||1;
        assert.ok(d>=48&&d<=h*.165,"enough room for a touch target, clear of the strand");
        assert.ok(Math.max(cw,gw)*scale<=d*.73,"number fits the progress ring");
        assert.ok((ch+gh)*scale<=d*.68,"target fits the progress ring");
    }
    out.push({reducedMotion,rapidReleases:1000,opens,strikes,goals:[33,99,100],result:"pass"});
}
console.log(JSON.stringify(out));

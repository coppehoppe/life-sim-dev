"""Playwright Chromium test. Optional first argument is a screenshot directory."""
from pathlib import Path
from shutil import which
import sys
from playwright.sync_api import sync_playwright

html = (Path(__file__).resolve().parents[1]/"life-v12.html").read_text()
output = Path(sys.argv[1]) if len(sys.argv)>1 else None
if output:
    output.mkdir(parents=True,exist_ok=True)

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=which("chromium"))
    page = browser.new_page(is_mobile=True,has_touch=True)
    page.set_default_timeout(10000)
    errors = []
    page.on("pageerror",lambda err:errors.append(str(err)))
    page.route("**/life-v12.html*",lambda route:route.fulfill(content_type="text/html",body=html))
    run, tap = page.evaluate,page.tap
    # Observe the real signal sent to Chromium's destination, without replacing
    # the Web Audio clock, oscillators, envelopes or gain controls.
    page.add_init_script("""(()=>{
      window.bass=[];
      const start=OscillatorNode.prototype.start;
      OscillatorNode.prototype.start=function(at){
        if(this.frequency.value<150)bass.push(Math.round(69+12*Math.log2(this.frequency.value/440)));
        return start.call(this,at);
      };
      window.probes=[];
      window.audioContexts=[];
      if(location.search.includes('noStorage')){
        Object.defineProperty(window,'localStorage',{get(){throw new Error('storage denied')}});
      }
      if(location.search.includes('failedAudio')){
        window.AudioContext=class {constructor(){throw new Error('Audio unavailable')}};
        return;
      }
      if(location.search.includes('unsupported')){
        window.AudioContext=window.webkitAudioContext=undefined;
        return;
      }
      for(const name of ['AudioContext','webkitAudioContext']){
        if(!window[name])continue;
        const Base=window[name];
        window[name]=class extends Base {
          constructor(...args){super(...args);audioContexts.push(this)}
        };
      }
      const connect=AudioNode.prototype.connect;
      AudioNode.prototype.connect=function(target,...args){
        const result=connect.call(this,target,...args);
        if(target===this.context.destination){
          const meter=this.context.createAnalyser();
          meter.fftSize=8192;
          connect.call(this,meter);
          probes.push({node:this,meter,peak:0});
        }
        return result;
      };
      const buffer=new Float32Array(8192);
      setInterval(()=>{
        for(const p of probes){
          p.meter.getFloatTimeDomainData(buffer);
          for(const v of buffer)p.peak=Math.max(p.peak,Math.abs(v));
        }
      },35);
      window.readPeaks=()=>probes.map(p=>p.peak);
      window.resetPeaks=()=>probes.forEach(p=>p.peak=0);
      window.visibility=hidden=>{
        Object.defineProperty(document,'hidden',{configurable:true,value:hidden});
        Object.defineProperty(document,'visibilityState',{configurable:true,value:hidden?'hidden':'visible'});
        document.dispatchEvent(new Event('visibilitychange'));
      };
    })()""")

    def load(query):
        page.goto("http://127.0.0.1/life-v12.html"+query)
        page.wait_for_function("elapsed>0")
        run("running=false")
        assert run("audioContexts.length===0")

    def volume(music,effect):
        for name,value in [("music",music),("effect",effect)]:
            slider=page.locator("#"+name+"Volume")
            assert slider.get_attribute("type")=="range"
            assert run("el=>+el.min===0&&+el.max===100",slider.element_handle())
            slider.fill(str(value))
            assert int(slider.input_value())==value

    def saved():
        return run("JSON.parse(localStorage.getItem('eldia.sound.v1'))")

    def silence():
        # Let previous notes and the 8192-sample analyser window drain.
        page.wait_for_timeout(700)
        run("resetPeaks()")
        page.wait_for_timeout(400)
        assert run("readPeaks().every(p=>p<0.000001)"),run("readPeaks()")

    def signal(label):
        page.wait_for_function("readPeaks().some(p=>p>0.00001)",timeout=5000)
        peaks=run("readPeaks()")
        assert max(peaks)<1,peaks
        print(label,peaks)

    def speak():
        tap("#talk")
        assert page.is_visible("#conversation")
        tap("[data-topic=greeting]")
        tap("#conversationClose")
        assert not page.is_visible("#conversation")

    page.set_viewport_size(dict(width=320,height=568))
    load("")
    assert not page.is_visible("#musicVolume")
    speak()
    assert run("audioContexts.length===0")
    print("Normal mode PASS")
    load("?art=town")
    tap("[data-view=options]")
    assert page.input_value("#musicVolume")=="45" and page.input_value("#effectVolume")=="55"
    page.wait_for_function("audioContexts.length===1&&audioContexts[0].state==='running'")
    signal("music")
    if output:
        page.screenshot(path=output/"320-sound.png")
    assert run("probes.length===2&&probes[1].peak===0")
    volume(0,100)
    silence()
    tap("#talk")
    signal("conversation")
    assert run("probes[0].peak===0&&probes[1].peak>0")
    silence()
    tap("[data-topic=greeting]")
    signal("topic")
    tap("#conversationClose")
    silence()
    run("visit(29)")
    signal("travel")
    assert run("area===29&&probes[0].peak===0&&probes[1].peak>0")
    volume(100,0)
    page.wait_for_timeout(700)
    run("resetPeaks();visit(0)")
    signal("music only")
    assert run("probes[1].peak===0&&probes[0].peak>0")
    # Observe the bass of each scheduled downbeat, with travel sounds disabled.
    run("bass.length=0;visit(FARM)")
    page.wait_for_function("bass.length>=1")
    assert run("bass[0]===36")
    run("visit(lookup('NWW'))")
    page.wait_for_function("bass.length>=3")
    assert run("bass[1]===43&&bass[2]===45")
    run("bass.length=0;visit(0)")
    page.wait_for_function("bass.length>=1")
    assert run("bass[0]===43&&audioContexts.length===1")
    signal("fields and return")
    tap("#muteSound")
    silence()
    assert page.get_attribute("#muteSound","aria-pressed")=="true"
    volume(31,76)
    assert saved()==dict(music=31,effect=76,muted=True)
    run("visit(29);visit(0)")
    silence()
    page.set_viewport_size(dict(width=390,height=844))
    load("?art=town")
    tap("[data-view=options]")
    assert page.input_value("#musicVolume")=="31" and page.input_value("#effectVolume")=="76"
    assert page.get_attribute("#muteSound","aria-pressed")=="true"
    silence()
    if output:
        page.screenshot(path=output/"390-muted.png")
    tap("#muteSound")
    signal("unmute")
    assert saved()==dict(music=31,effect=76,muted=False)
    page.wait_for_function("Math.abs(probes[0].node.gain.value-.31)<.001&&Math.abs(probes[1].node.gain.value-.76)<.001")
    run("visibility(true)")
    page.wait_for_function("audioContexts[0].state==='suspended'")
    t=run("audioContexts[0].currentTime")
    page.wait_for_timeout(180)
    assert run("audioContexts[0].currentTime")==t
    run("elapsed=451;visibility(false)")
    page.wait_for_function("audioContexts[0].state==='running'")
    page.wait_for_timeout(3000)
    run("resetPeaks()")
    signal("night")
    assert run("audioContexts.length===1&&probes[1].peak===0")
    load("?art=town&unsupported")
    speak()
    run("visit(29);draw()")
    assert run("area===29&&player.zone===29")
    assert "非対応" in page.inner_text("#soundStatus")
    load("?art=town&failedAudio")
    speak()
    assert "再生できません" in page.inner_text("#soundStatus")
    load("?art=town&noStorage")
    tap("[data-view=options]")
    volume(80,20)
    assert "今回のみ" in page.inner_text("#soundStatus")
    signal("storage denied")
    assert not errors, errors
    browser.close()
    print("PASS")

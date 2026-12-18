import pathlib,shutil,subprocess,tempfile,unittest

MOCK = """
class E {
  constructor(tagName){this.tagName=tagName;this.children=[];this.dataset={};this.style={};
    this.classList={toggle(){}};this.scrollTop=0;}
  setAttribute(k,v){this[k]=v;}
  append(...es){this.children.push(...es);for(const e of es)e.parentElement=this;}
  replaceChildren(){this.children=[];}
  addEventListener(){}
  querySelectorAll(tag){return this.children.flatMap(e=>[...(e.tagName===tag?[e]:[]),...e.querySelectorAll(tag)]);}
}
const ids={};const document={getElementById(id){if(!ids[id]){ids[id]=new E(id);ids[id].parentElement=new E('parent');}return ids[id];},
createElementNS(ns,t){return new E(t);},createElement(t){return new E(t);},addEventListener(){}};
"""
ASSERTIONS = """
archive=Array.from({length:13},(_,i)=>({id:''+i,logs:'TEST '+i,seconds:10,
 points:[[40.40+i*.01,-3.70,2,1],[40.401+i*.01,-3.701,2,10]]}));routes=archive.slice(0,10);
if(overview!=='all'||visibleRoutes().length!==13)throw Error('All routes must be visible initially');
list();
const input0=$('list').querySelectorAll('input')[0];
if(!input0.checked)throw Error('Route filters are checked initially');
const colorsSeen=new Set(archive.map(r=>routeColor(r.id)));
if(colorsSeen.size!==13)throw Error('Colors must not repeat through 13 routes');
input0.checked=false;input0.onchange();
if(visibleRoutes().length!==12)throw Error('Checkbox must remove just one flight');
$('markNone').onclick();
if(visibleRoutes().length!==0)throw Error('Uncheck all');
$('markAll').onclick();
if(visibleRoutes().length!==13)throw Error('Check all');
archive[1].points.at(-1)[0]=archive[0].points[0][0]+.0001;
archive[1].points.at(-1)[1]=archive[0].points[0][1];
if(nearbyLinks(visibleRoutes()).length!==1)throw Error('Only adjacent nearby endpoints are linked');
toggleRoute(archive[1].id,false);
if(nearbyLinks(visibleRoutes()).length!==0)throw Error('A hidden flight cannot be linked');
$('markAll').onclick();
$('allFlights').onclick();
if(visibleRoutes().length!==13 || svg.querySelectorAll('polyline').length!==13)
 throw Error('All 13 flights should render independently');
$('all').onclick();
if(visibleRoutes().length!==10 || svg.querySelectorAll('polyline').length!==10)
 throw Error('Recent overview must keep the ten-flight limit');
select('12');
if(visibleRoutes().length!==1 || svg.querySelectorAll('polyline').length!==1)
 throw Error('An archived flight should remain selectable');
step(1);
if(active!=='0'||visibleRoutes().length!==1)throw Error('Arrows must return to the recent list');
"""
class Overview(unittest.TestCase):
    def test_all_flights_draw_independent_polylines(self):
        interpreter=shutil.which('node') or shutil.which('gjs')
        if not interpreter:
            self.skipTest("Node.js or GJS required for the viewer test")
        h=pathlib.Path(__file__).with_name('visor.html').read_text(encoding='utf-8')
        js=h.split('<script>',1)[1].split('</script>',1)[0].rsplit('poll()',1)[0]
        with tempfile.TemporaryDirectory() as d:
            script=pathlib.Path(d)/'overview.js'
            script.write_text(MOCK+js+ASSERTIONS,encoding='utf-8')
            subprocess.run([interpreter,str(script)],timeout=10,check=True)
if __name__=='__main__':unittest.main()

const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const path = require("node:path");
const os = require("node:os");
const {spawnSync} = require("node:child_process");
const root = path.resolve(__dirname,"..");

test("review controller to local JSON to real Mirror CLI", async () => {
  const controls = {};
  const el = id => controls[id] ??= {value:"", checked:false, addEventListener(n,fn){this[n]=fn;}};
  const form = {reset(){for(const e of Object.values(controls)){e.value=""; e.checked=false;}},
    addEventListener(n,fn){this[n]=fn;}};
  let blob;
  let downloads = 0;
  const document = {getElementById:el, querySelector:()=>form,
    createElement:()=>({click(){downloads++;}})};
  vm.runInNewContext(fs.readFileSync(path.join(root,"extension/review.js"),"utf8"),
    {document, location:{hash:""}, Blob, setTimeout:()=>{},
     URL:{createObjectURL:b=>{blob=b;return "blob:test";}, revokeObjectURL:()=>{}}});
  const submit = () => form.submit({preventDefault(){}});
  el("thread").value = "demo-ocre";
  el("source").value = "claude";
  el("body").value = "Decidí probar cerámica el jueves en el taller.";
  submit();
  assert.equal(downloads,0);
  el("mine").checked = true;
  el("when").value = "unknown";
  submit();
  assert.equal(downloads,0);
  el("when").value = "2026-05-04T12:00:00Z";
  submit();
  assert.equal(downloads,1);
  assert.equal(el("mine").checked,false);
  assert.equal(el("body").value,"");
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(),"mirror-review-"));
  try {
    const filename = path.join(tmp,"selected.json");
    fs.writeFileSync(filename,await blob.text());
    const cli = (...args) => spawnSync(process.env.MIRROR_PYTHON || "python3",[path.join(root,"mirror.py"),...args],{
      encoding:"utf8", env:{PATH:process.env.PATH, MIRROR_DATA_DIR:path.join(tmp,"data"),
        MIRROR_KEY_DIR:path.join(tmp,"keys"), PYTHONDONTWRITEBYTECODE:"1"}});
    const ok = (...args) => {const q=cli(...args); assert.equal(q.status,0,q.stderr); return JSON.parse(q.stdout);};
    ok("init");
    ok("import","chatgpt",path.join(root,"examples/synthetic/chatgpt.json"),"--consent");
    assert.notEqual(cli("import","selection",filename,"--consent").status,0);
    ok("grant","claude");
    assert.equal(ok("import","selection",filename,"--consent").added,1);
    assert.equal(ok("import","selection",filename,"--consent").unchanged,1);
    ok("revoke","claude");
    assert.notEqual(cli("import","selection",filename,"--consent").status,0);
    const at="2026-05-08T12:00:00Z";
    ok("schedule","--hours","24","--start",at);
    assert.equal(ok("tick","--at",at).status,"generated");
    assert.deepEqual(ok("show").insight.evidence.map(e=>e.kind),["history","selection"]);
  } finally {fs.rmSync(tmp,{recursive:true,force:true});}
});

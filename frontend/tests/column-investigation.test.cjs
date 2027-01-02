function assertColumnMount(ts,assert,source){
  const sf=ts.createSourceFile('App.tsx',source,ts.ScriptTarget.Latest,true,ts.ScriptKind.TSX);
  assert.equal(sf.parseDiagnostics.length,0,'App JSX parses');
  const text=n=>n.getText(sf);
  const eq=(n,name)=>ts.isIdentifier(n)&&n.text===name;
  const binary=(n,op)=>ts.isBinaryExpression(n)&&n.operatorToken.kind===op;
  const route=n=>binary(n,ts.SyntaxKind.AmpersandAmpersandToken)&&eq(n.right,'profile')&&binary(n.left,ts.SyntaxKind.EqualsEqualsEqualsToken)&&eq(n.left.left,'page')&&ts.isStringLiteral(n.left.right)&&n.left.right.text==='understand';
  const imports=sf.statements.filter(n=>ts.isImportDeclaration(n)&&ts.isStringLiteral(n.moduleSpecifier)&&n.moduleSpecifier.text==='./ColumnInvestigation'&&n.importClause&&!n.importClause.isTypeOnly&&n.importClause.namedBindings&&ts.isNamedImports(n.importClause.namedBindings)&&n.importClause.namedBindings.elements.some(e=>!e.isTypeOnly&&e.name.text==='ColumnInvestigation'&&(!e.propertyName||e.propertyName.text==='ColumnInvestigation')));
  assert.equal(imports.length,1,'dedicated component imported');
  const mounts=[];
  function walk(n){
    if(ts.isJsxSelfClosingElement(n)&&text(n.tagName)==='ColumnInvestigation')mounts.push(n);
    if(ts.isJsxElement(n)&&text(n.openingElement.tagName)==='h2')assert.notEqual(n.children.map(c=>text(c)).join('').trim(),'Column intelligence','no shallow heading');
    ts.forEachChild(n,walk);
  }
  walk(sf);
  assert.equal(mounts.length,1,'dedicated component mounted once');
  const m=mounts[0];
  let within=false;
  for(let n=m;n.parent;n=n.parent){const p=n.parent;if(binary(p,ts.SyntaxKind.AmpersandAmpersandToken)&&p.right===n&&route(p.left)){within=true;break;}}
  assert.ok(within,'mount is in understand/profile branch');
  assert.ok(m.attributes.properties.every(p=>ts.isJsxAttribute(p)),'no spread overriding required props');
  const prop=name=>{const a=m.attributes.properties.filter(p=>ts.isJsxAttribute(p)&&text(p.name)===name);assert.equal(a.length,1,'one '+name+' prop');assert.ok(a[0].initializer&&ts.isJsxExpression(a[0].initializer)&&a[0].initializer.expression,'expression for '+name);return a[0].initializer.expression;};
  for(const name of ['key','projectId']){const e=prop(name);assert.ok(ts.isPropertyAccessExpression(e)&&eq(e.expression,'project')&&e.name.text==='id',name+' binds project.id');}
  assert.ok(eq(prop('versionToken'),'qualityVersion'),'version bound to current quality version');
  const cb=prop('onUnsavedChange');
  assert.ok(ts.isArrowFunction(cb)&&cb.parameters.length===1&&eq(cb.parameters[0].name,'dirty')&&ts.isBlock(cb.body),'unsaved callback');
  const stmts=cb.body.statements;
  assert.equal(stmts.length,2,'callback retains embedded guard and draft routing');
  const [guard,change]=stmts;
  assert.ok(ts.isIfStatement(guard)&&eq(guard.expression,'embedded')&&ts.isReturnStatement(guard.thenStatement)&&!guard.thenStatement.expression&&!guard.elseStatement,'embedded guard');
  function call(st,name){return st&&ts.isExpressionStatement(st)&&ts.isCallExpression(st.expression)&&eq(st.expression.expression,name)&&!!st.expression.questionDotToken&&st.expression.arguments.length===1&&ts.isStringLiteral(st.expression.arguments[0])&&st.expression.arguments[0].text==='understand';}
  assert.ok(ts.isIfStatement(change)&&eq(change.expression,'dirty')&&call(change.thenStatement,'onPrimaryDraftEdited')&&call(change.elseStatement,'onPrimaryDraftCleared'),'unsaved draft notifications');
}
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const src=fs.readFileSync(path.join(__dirname,'../src/ColumnInvestigation.tsx'),'utf8');
const app=fs.readFileSync(path.join(__dirname,'../src/App.tsx'),'utf8');
const css=fs.readFileSync(path.join(__dirname,'../src/column-investigation.css'),'utf8');

test('Your data includes the dedicated full column investigator in place of shallow table',()=>{
 assert.match(app,/import \{ColumnInvestigation\} from '\.\/ColumnInvestigation'/);
 assertColumnMount(require('typescript'),assert,app);
 assert.doesNotMatch(app,/<h2>Column intelligence<\/h2>/);
});

test('dictionary exposes physical dtype and explicitly provisional analytical role',()=>{
 assert.match(src,/<th scope="col">Stored dtype<\/th>/);
 assert.match(src,/<th scope="col">Analytical role<\/th>/);
 assert.match(src,/Stored dtype/);
 assert.match(src,/role_explanation/);
 assert.match(src,/Date-like and numeric-like strings remain text/);
 assert.match(src,/Sort columns/);
 assert.match(src,/Search columns by name or type/);
});

test('column drill-down is version-aware, bounded and does not mutate source data',()=>{
 assert.match(src,/get<Dictionary>\(\`\/projects\/\$\{projectId\}\/columns\/overview\`\)/);
 assert.match(src,/expected_version=\$\{dictionary\.version\}/);
 assert.match(src,/setDictionary\(null\);setDetail\(null\);setSelected\(''\)/);
 assert.match(src,/if\(data\.version!==dictionary\.version\)/);
 assert.match(src,/sample_rows/);
 assert.match(src,/invalid_or_nonfinite/);
 assert.doesNotMatch(src,/post<|put<|deleteRequest/);
});

test('responsive inspector supports row examples and consistent focus states',()=>{
 assert.match(src,/Most frequent values/);
 assert.match(src,/Numerical profile/);
 assert.match(src,/Source-order sample/);
 assert.match(src,/aria-pressed=\{selected===col\.name\}/);
 assert.match(css,/@media\(max-width:1050px\)/);
 assert.match(css,/\.po-col-field:focus-visible/);
});

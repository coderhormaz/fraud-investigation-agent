import base64

JS1 = """(function(){var inputs=Array.from(document.querySelectorAll('input'));var t=inputs.find(function(i){return (i.placeholder||'').indexOf('My_Test_Key')>=0;});if(!t)return 'no-input';var s=Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype,'value').set;s.call(t,'hhgoa-key');t.dispatchEvent(new Event('input',{bubbles:true}));return 'filled:'+t.value;})()"""

JS2 = """(function(){var els=Array.from(document.querySelectorAll('*'));var t=els.find(function(e){return e.children.length===0&&(e.textContent||'').trim()==='Select a workspace';});if(!t)return 'no-dd';(t.closest('div')||t).click();return 'opened';})()"""

JS3 = """(function(){var els=Array.from(document.querySelectorAll('*'));var t=els.find(function(e){return e.children.length===0&&(e.textContent||'').trim()==='MyWorkspace';});if(!t)return 'no-opt';t.click();return 'picked';})()"""

JS4 = """(function(){var b=Array.from(document.querySelectorAll('button')).find(function(x){return x.textContent.trim()==='Create'&&!x.disabled;});if(!b)return 'no-create';b.click();return 'created';})()"""

for i, j in enumerate([JS1, JS2, JS3, JS4], 1):
    open(f'C:\\Users\\Hormaz\\AppData\\Local\\Temp\\opencode\\js{i}.b64', 'w').write(base64.b64encode(j.encode()).decode())
print('b64 files written')

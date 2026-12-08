/* 360 Studios conversational assistant. Uses the existing server-side AI endpoint; no browser API keys. */
(function(){
  'use strict';
  function init(){
    if(document.querySelector('.as-fab')) return;
    var fab=document.createElement('button');fab.className='as-fab';fab.type='button';fab.setAttribute('aria-expanded','false');fab.setAttribute('aria-controls','studioAssistant');
    fab.innerHTML='<span aria-hidden="true">✳</span><span>Ask the Studio</span>';
    var panel=document.createElement('section');panel.className='as-panel';panel.id='studioAssistant';panel.setAttribute('aria-label','360 Studios assistant');
    panel.innerHTML='<div class="as-head"><div><b>Let’s talk about your story</b><small>360 Studios · Digital concierge</small></div><button class="as-x" type="button" aria-label="Close assistant">×</button></div><div class="as-log" role="log" aria-live="polite"><div class="as-msg bot">Hello. I can help you explore our photography services, styles and booking process. What are you planning?</div></div><div class="as-chips"><button type="button">Wedding photography</button><button type="button">Explore packages</button><button type="button">Destination shoot</button></div><form class="as-form"><label class="sr-only" for="assistantMessage">Your message</label><textarea id="assistantMessage" rows="1" maxlength="2000" placeholder="Write your message…" required></textarea><button type="submit" aria-label="Send message">↗</button></form><p class="as-note">Replies are AI-assisted. Dates and bookings are confirmed by the studio.</p>';
    document.body.append(fab,panel);
    var log=panel.querySelector('.as-log'),form=panel.querySelector('form'),input=panel.querySelector('textarea'),send=panel.querySelector('form button'),messages=[];
    function toggle(open){panel.classList.toggle('open',open);fab.setAttribute('aria-expanded',String(open));if(open)input.focus();}
    fab.addEventListener('click',function(){toggle(!panel.classList.contains('open'));});panel.querySelector('.as-x').addEventListener('click',function(){toggle(false);fab.focus();});
    function bubble(text,who){var el=document.createElement('div');el.className='as-msg '+who;el.textContent=text;log.appendChild(el);log.scrollTop=log.scrollHeight;}
    function ask(text){if(!text.trim())return;messages.push({role:'user',content:text.trim()});bubble(text.trim(),'me');input.value='';send.disabled=true;var wait=document.createElement('div');wait.className='as-typing';wait.textContent='Thinking…';log.appendChild(wait);log.scrollTop=log.scrollHeight;
      fetch((window.studioApi?window.studioApi('/assistant'):'/api/assistant'),{method:'POST',headers:{'Content-Type':'application/json','Accept':'application/json'},body:JSON.stringify({messages:messages,mode:'chat'})})
      .then(function(r){return r.json().then(function(d){if(!r.ok)throw new Error((d.detail&&d.detail[0]&&d.detail[0].msg)||'The assistant is temporarily unavailable.');return d;});})
      .then(function(d){var reply=d.reply||'Please try again or contact the studio on WhatsApp.';messages.push({role:'assistant',content:reply});bubble(reply,'bot');})
      .catch(function(e){bubble(e.message+' You can also reach us on WhatsApp: +91 90792 37738.','err');})
      .finally(function(){wait.remove();send.disabled=false;input.focus();});
    }
    form.addEventListener('submit',function(e){e.preventDefault();ask(input.value);});panel.querySelectorAll('.as-chips button').forEach(function(b){b.addEventListener('click',function(){ask(b.textContent);});});
    document.addEventListener('keydown',function(e){if(e.key==='Escape'&&panel.classList.contains('open'))toggle(false);});
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);else init();
})();

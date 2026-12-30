const $ = selector => document.querySelector(selector);
const modes = ['Eclipse','Halo','Stereo','Dusk','Steady','Saturn','Vortex','Singularity','Rush','Phoenix','Nebula','Rain','Natural'];
const keys = '1234567890-=c';
const preview = $('#preview');
const still = $('canvas');
let mode = 0;
let paused = matchMedia('(prefers-reduced-motion: reduce)').matches;

function playback() {
  if (paused && preview.naturalWidth) {
    still.getContext('2d').drawImage(preview,0,0);
    still.setAttribute('aria-label', preview.alt);
  }
  still.hidden = !paused;
  preview.hidden = paused;
  $('#pause').textContent = paused ? '▶' : 'Ⅱ';
  $('#pause').setAttribute('aria-label', paused ? 'Play preview' : 'Pause preview');
}
function show(index) {
  mode = (index + modes.length) % modes.length;
  const name = modes[mode];
  preview.src = name.toLowerCase() + '.gif';
  preview.alt = name + ' visualization';
  $('.mode').innerHTML = name === 'Natural' ? '<small>C</small> Natural' : '<small>' + String(mode+1).padStart(2,'0') + '</small> ' + name;
  Array.from($('#dots').children).forEach((dot,i) => dot.setAttribute('aria-pressed',i===mode));
}
modes.forEach((name,i) => {
  const button = document.createElement('button');
  button.title = name + ' (' + keys[i] + ')';
  button.setAttribute('aria-label',name);
  button.onclick = () => show(i);
  $('#dots').append(button);
});
preview.onload = playback;
$('#pause').onclick = () => { paused = !paused; playback(); };
$('#prev').onclick = () => show(mode-1);
$('#next').onclick = () => show(mode+1);
document.addEventListener('keydown', event => {
  if ($('dialog[open]') || event.metaKey || event.altKey || event.ctrlKey) return;
  if (event.key === 'ArrowLeft') show(mode-1);
  if (event.key === 'ArrowRight') show(mode+1);
  if (event.key.length === 1 && keys.includes(event.key)) show(keys.indexOf(event.key));
});
show(0);
playback();

for (const button of document.querySelectorAll('[data-open]')) {
  button.onclick = () => document.getElementById(button.dataset.open).showModal();
}
for (const dialog of document.querySelectorAll('dialog')) {
  dialog.querySelector('.close').onclick = () => dialog.close();
  dialog.onclick = event => { if (event.target === dialog) {
    const r = dialog.getBoundingClientRect();
    if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom) dialog.close();
  } };
}
const arch = $('code').textContent;
$('#distro').onchange = event => {
  $('code').textContent = event.target.selectedIndex
    ? 'sudo apt install python3 pipx libfftw3-single3 pulseaudio-utils' : arch;
};
for (const button of document.querySelectorAll('.command button')) {
  button.onclick = async () => {
    const code = button.previousElementSibling;
    try {
      await navigator.clipboard.writeText(code.textContent);
      button.textContent = 'Copied!';
    } catch {
      const range = document.createRange();
      range.selectNodeContents(code);
      getSelection().removeAllRanges();
      getSelection().addRange(range);
      button.textContent = 'Ctrl+C';
    }
    setTimeout(() => button.textContent = 'Copy',1800);
  };
}
for (let i=0; i<36; i++) {
  const star = document.createElement('i');
  star.className = 'star';
  star.style.cssText = 'left:'+Math.random()*100+'%;top:'+Math.random()*100+'%;animation-delay:-'+Math.random()*10+'s';
  $('.landscape').append(star);
}

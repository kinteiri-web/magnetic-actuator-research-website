const topBtn=document.getElementById('topBtn');
window.addEventListener('scroll',()=>{topBtn.style.display=window.scrollY>600?'block':'none'});
topBtn.addEventListener('click',()=>window.scrollTo({top:0,behavior:'smooth'}));
document.querySelectorAll('.paper-card').forEach(card=>{
  card.addEventListener('mouseenter',()=>card.style.transform='translateY(-2px)');
  card.addEventListener('mouseleave',()=>card.style.transform='translateY(0)');
});

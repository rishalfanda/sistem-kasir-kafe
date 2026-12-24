'use strict';
const $ = s => document.querySelector(s);
const money = n => 'Rp' + n.toLocaleString('id-ID');
const esc = s => String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const today = () => new Date().toLocaleDateString('sv-SE');
const icons = {
 search:'<circle cx="10.5" cy="10.5" r="7"/><path d="m16 16 5 5"/>',
 sliders:'<path d="M3 7h3m6 0h9M3 17h9m6 0h3"/><circle cx="9" cy="7" r="3"/><circle cx="15" cy="17" r="3"/>',
 grid:'<g fill="currentColor" stroke="none"><rect x="2" y="2" width="8.6" height="8.6" rx="2.4"/><rect x="13.4" y="2" width="8.6" height="8.6" rx="2.4"/><rect x="2" y="13.4" width="8.6" height="8.6" rx="2.4"/><rect x="13.4" y="13.4" width="8.6" height="8.6" rx="2.4"/></g>',
 cup:'<path d="M3 9h14v5a6 6 0 0 1-6 6H9a6 6 0 0 1-6-6ZM17 10h2a3 3 0 0 1 0 6h-2M6 3v2m4-2v2m4-2v2"/>',
 soda:'<path d="M5 7h14l-2 14H7ZM4 7h16m-9 0 2-5h4M6 12q3-2 6 0t6 0"/>',
 fork:'<path d="M4 3v5a3.5 3.5 0 0 0 7 0V3M7.5 3v18M19 21V3q-5 3-4 11h4"/>',
 pastry:'<path d="M3 10h18v10H3zM3 10l10-5q6 0 8 5M3 15q2-3 4.5 0t4.5 0 4.5 0 4.5 0"/><circle cx="11" cy="4" r="2"/>',
 user:'<g fill="currentColor" stroke="none"><circle cx="12" cy="7.5" r="4.5"/><path d="M3.5 20c0-8.5 17-8.5 17 0q-8.5 3-17 0"/></g>',
 trash:'<path d="M3 6h18M9 6V3h6v3M5 6l1 13q0 2 2 2h8q2 0 2-2l1-13M10 10v7m4-7v7"/>',
 edit:'<path d="M12 4H6a3 3 0 0 0-3 3v11a3 3 0 0 0 3 3h11a3 3 0 0 0 3-3v-6M10 11l8-8a2.1 2.1 0 0 1 3 3l-8 8-4 1Z"/>',
 wallet:'<path d="M20 8V6q0-1-2-1H5a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-3M3 7q0 1 2 1h14q2 0 2 2v2M21 12h-5a2 2 0 0 0 0 4h5Z"/>',
 percent:'<path d="M4 5v14l1 1h14l1-1V5l-1-1H5ZM9 15l6-6"/><circle cx="9" cy="9" r=".65"/><circle cx="15" cy="15" r=".65"/>',
 plus:'<path d="M5 12h14M12 5v14"/>',minus:'<path d="M5 12h14"/>',
 back:'<path d="m14 5-7 7 7 7M7 12h14"/>',close:'<path d="M6 6l12 12M6 18 18 6"/>',
 pie:'<path d="M10 3a9 9 0 1 0 11 11H10ZM14 2a9 9 0 0 1 8 8h-8Z"/>',
 receipt:'<path d="M5 3h14v18l-3.5-2-3.5 2-3.5-2L5 21ZM9 8h6m-6 4h6"/>',
 book:'<path d="M3 4q5-2 9 1 4-3 9-1v15q-5-2-9 1-4-3-9-1ZM12 5v15M6 8h2m8 0h2M6 12h2m8 0h2"/>',
 print:'<path d="M6 9V3h12v6M6 17H3V9h18v8h-3M6 14h12v7H6z"/>'
};
const icon = name => `<svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[name]}</svg>`;
document.querySelectorAll('[data-icon]').forEach(el => el.innerHTML=icon(el.dataset.icon));
const categories = {'Semua':'grid','Kopi':'cup','Non-Kopi':'soda','Makanan':'fork','Pastri':'pastry'};
const photo = i => i == null ? `<span class="photo blank">${icon('cup')}</span>` :
 `<span class="photo" style="--x:${i%4*100/3}%;--y:${Math.floor(i/4)*100/3}%"></span>`;
let menu=[], category='Semua', sortBy='default', currentView='pos', salesDay=today();
const newOrder = () => ({items:[], customer:'', table:'', service:'Makan di sini', percent:0, requestId:crypto.randomUUID()});
let cart = newOrder(), session=null;
const dialog = $('#dialog');
let toastTimer;
function toast(text){
 clearTimeout(toastTimer);
 $('#toast').textContent=text;
 $('#toast').hidden=false;
 toastTimer=setTimeout(()=>$('#toast').hidden=true,3500);
}
async function api(path,data){
 const headers=session?{'X-Kopiku-CSRF':session.csrf}:{};
 const res=await fetch('/api/'+path,data ? {method:'POST',headers:{...headers,'Content-Type':'application/json'},body:JSON.stringify(data)} : {headers});
 const result=await res.json();
 if(res.status===401 && session && path!=='password') lockScreen();
 if(!res.ok) throw new Error(result.error || 'Gagal menyimpan data.');
 return result;
}
const errorText = e => e instanceof TypeError ? 'Koneksi terputus. Periksa server lokal.' : e.message;
function modal(title,body,submit,action){
 dialog.innerHTML=`<form id="form"><div class="heading"><h2 id="dialogTitle">${title}</h2>
   <button class="icon-button" id="cancel" type="button" aria-label="Tutup">${icon('close')}</button></div>
   ${body}<p role="alert" class="error" hidden></p>
   ${submit ? `<div class="actions"><button type="button" class="secondary" id="back">Batal</button><button class="primary">${submit}</button></div>` : ''}</form>`;
 $('#cancel').onclick=()=>dialog.close();
 if(submit) $('#back').onclick=()=>dialog.close();
 $('#form').onsubmit=async e=>{
   e.preventDefault();
   if(!action || dialog.hasAttribute('aria-busy')) return;
   const form=e.currentTarget;
   const data=Object.fromEntries(new FormData(form));
   dialog.setAttribute('aria-busy','true');
   form.querySelectorAll('button').forEach(btn=>btn.disabled=true);
   try {
     await action(data);
     if(form.isConnected) dialog.close();
   } catch (err) {
     $('.error').hidden=false;
     $('.error').textContent=errorText(err);
   } finally {
     dialog.removeAttribute('aria-busy');
     form.querySelectorAll('button').forEach(btn=>btn.disabled=false);
   }
 };
 if(!dialog.open) dialog.showModal();
 dialog.scrollTop=0;
}
dialog.oncancel=e=>{if(dialog.hasAttribute('aria-busy')) e.preventDefault()};
const field=(label,name,value='',extra='')=>`<label class="field">${label}<input name="${name}" value="${esc(value)}" ${extra}></label>`;
function select(label,name,values,value){
 return `<label class="field">${label}<select name="${name}">${Object.entries(values).map(([v,t])=>`<option value="${v}" ${v===value?'selected':''}>${t}</option>`).join('')}</select></label>`;
}
function drawCatalog(){
 $('#categories').innerHTML=Object.entries(categories).map(([key,i])=>
  `<button data-category="${key}" aria-pressed="${key===category}"><span>${icon(i)}</span>${key}</button>`).join('');
 const query=$('#query').value.trim().toLowerCase();
 const shown=menu.filter(p=>(category==='Semua'||p.category===category)&&p.name.toLowerCase().includes(query));
 if(sortBy==='name') shown.sort((a,b)=>a.name.localeCompare(b.name,'id'));
 if(sortBy==='low') shown.sort((a,b)=>a.price-b.price);
 if(sortBy==='high') shown.sort((a,b)=>b.price-a.price);
 $('#products').innerHTML=shown.map(p=>`
   <button class="product" data-id="${p.id}" aria-label="Tambah ${esc(p.name)}, ${money(p.price)}" ${p.available?'':'disabled'}>
   ${photo(p.photo)}${p.available?'':'<span class="badge">Habis</span>'}
   <h3 title="${esc(p.name)}">${esc(p.name)}</h3>
   <span class="row">${money(p.price)}<span class="add"></span></span></button>`).join('') ||
   '<p class="blank-state">Menu tidak ditemukan.</p>';
 markItems();
}
function markItems(){
 document.querySelectorAll('.product').forEach(el=>{
  const qty=cart.items.find(x=>x.id===+el.dataset.id)?.qty;
  el.classList.toggle('selected',!!qty);
  el.querySelector('.add').innerHTML=qty || icon('plus');
 });
}
$('#categories').onclick=e=>{
 const btn=e.target.closest('button');
 if(btn){category=btn.dataset.category;drawCatalog()}
};
$('#query').oninput=drawCatalog;
$('#search').onsubmit=e=>{e.preventDefault(); drawCatalog();$('#query').blur()};
$('#sort').onclick=()=>modal('Urutkan menu',
 select('Urutan','sort',{default:'Urutan awal',name:'Nama A–Z',low:'Harga terendah',high:'Harga tertinggi'},sortBy),
 'Terapkan',data=>{sortBy=data.sort;$('#sort').classList.toggle('sorted',sortBy!=='default');drawCatalog()});
$('#products').onclick=e=>{
 const btn=e.target.closest('.product');
 if(btn) changeQty(+btn.dataset.id,1);
};
function changeQty(id,delta){
 const item=cart.items.find(x=>x.id===id);
 const p=menu.find(x=>x.id===id);
 if(delta>0 && !p?.available) return toast('Menu tidak tersedia.');
 if(item){
   if(item.qty+delta>99) return toast('Maksimal 99 per menu.');
   item.qty+=delta;
   if(!item.qty) cart.items=cart.items.filter(x=>x.id!==id);
 }else if(delta>0){
   if(cart.items.length>=100) return toast('Maksimal 100 jenis menu.');
   cart.items.push({id,qty:1,name:p.name,price:p.price});
 }
 drawOrder();
 if(!item) $('#lines').scrollTop=$('#lines').scrollHeight;
}
function totals(){
 const subtotal=cart.items.reduce((sum,i)=>sum+i.price*i.qty,0);
 const count=cart.items.reduce((sum,i)=>sum+i.qty,0);
 const discount=Math.floor(subtotal*cart.percent/100);
 return {subtotal,count,discount,total:subtotal-discount};
}
function drawOrder(){
 try {sessionStorage.setItem('order',JSON.stringify({session:session.user.session_id,cart}))} catch {}
 const {subtotal,count,discount,total}=totals();
 markItems();
 $('#customerText').innerHTML=esc(cart.customer||'Pelanggan Umum')+`<small>${cart.service}${cart.table?' · Meja '+esc(cart.table):''}</small>`;
 $('#clear').disabled=!count && !cart.customer && !cart.table && !cart.percent && cart.service==='Makan di sini';
 $('#pay').disabled=!count;
 $('#lines').innerHTML=count ? cart.items.map(i=>`<div class="line">
   ${photo(menu.find(p=>p.id===i.id)?.photo)}<div class="line-body">
   <div class="row"><b class="wrap">${esc(i.name)}</b><b>${money(i.price*i.qty)}</b></div>
   <div class="row"><small>${money(i.price)}</small>
   <div class="stepper"><button data-id="${i.id}" data-inc="-1" aria-label="Kurangi ${esc(i.name)}">${icon('minus')}</button>
   <span>${i.qty}</span><button data-id="${i.id}" data-inc="1" aria-label="Tambah satu ${esc(i.name)}">${icon('plus')}</button></div>
   </div></div></div>`).join('') : $('#empty').innerHTML;
 $('#count').textContent=`Subtotal (${count} item)`;
 $('#subtotal').textContent=money(subtotal);
 $('#discountRow').hidden=!cart.percent;
 $('#discountLabel').textContent='Diskon ('+cart.percent+'%)';
 $('#discountValue').textContent='−'+money(discount);
 $('#discountText').textContent=cart.percent?'Ubah Diskon':'Tambah Diskon';
 $('#total').textContent=money(total);
 $('#mobileCart').innerHTML=icon('receipt')+`Pesanan (${count}) <strong>${money(total)}</strong>`;
}
$('#lines').onclick=e=>{
 const btn=e.target.closest('[data-inc]');
 if(btn) changeQty(+btn.dataset.id,+btn.dataset.inc);
};
$('#mobileCart').onclick=()=>$('#order').classList.add('open');
$('#closeOrder').onclick=()=>$('#order').classList.remove('open');
$('#clear').onclick=()=>modal('Kosongkan pesanan?','<p>Semua item, diskon, dan data pelanggan saat ini akan dihapus dari keranjang.</p>','Kosongkan',()=>{cart=newOrder();drawOrder()});
$('#customer').onclick=()=>{
 const services={'Makan di sini':'Makan di sini','Bawa pulang':'Bawa pulang'};
 modal('Detail pesanan',
   field('Nama pelanggan','customer',cart.customer,'placeholder="Pelanggan Umum" maxlength="50" autofocus')+
   select('Jenis pesanan','service',services,cart.service)+field('Nomor meja','table',cart.table,'maxlength="12" placeholder="Opsional"'),
   'Simpan',data=>{
     Object.assign(cart,{customer:data.customer.trim(),service:data.service,table:data.service==='Makan di sini'?data.table.trim():''});
     drawOrder();
   });
 const service=$('[name=service]');
 service.onchange=()=>{$('[name=table]').parentElement.hidden=service.value!=='Makan di sini'};
 service.onchange();
};
$('#discount').onclick=()=>{
 const limit=session.discountLimit;
 modal('Diskon pesanan',field('Diskon (%) · Maksimal '+limit+'%','percent',cart.percent,`type="number" min="0" max="${limit}" required autofocus`)+
 '<div class="choices">'+[0,5,10,15,20].filter(n=>n<=limit).map(n=>`<button type="button" data-percent="${n}">${n?n+'%':'Hapus'}</button>`).join('')+'</div>',
 'Terapkan',data=>{cart.percent=+data.percent;drawOrder()});
 $('.choices').onclick=e=>{if(e.target.dataset.percent) $('[name=percent]').value=e.target.dataset.percent};
};
function pay(){
 const {total}=totals();
 let method='Tunai';
 modal('Pembayaran',`<div class="row amount">Total bayar <b>${money(total)}</b></div>
   <div class="choices" id="methods">${['Tunai','QRIS','Kartu'].map(m=>`<button type="button">${m}</button>`).join('')}</div>
   <div id="paymentFields"></div>`,'Selesaikan',async data=>{
     const paid=method==='Tunai'?Number(data.paid.replaceAll('.','')):total;
     if(!Number.isSafeInteger(paid) || paid<total) throw new Error('Uang tunai kurang.');
     const receipt=await api('sales',{...cart,total,paid,method,confirmed:!!data.confirmed});
     cart=newOrder();
     $('#order').classList.remove('open');
     drawOrder();
     showReceipt(receipt,true);
   });
 function update(){
   document.querySelectorAll('#methods button').forEach(btn=>btn.classList.toggle('on',btn.textContent===method));
   $('.error').hidden=true;
   if(method!=='Tunai'){
     $('#paymentFields').innerHTML=`<p>Proses pembayaran lewat ${method==='QRIS'?'QRIS kafe':'mesin EDC'} secara terpisah.</p>
      <label class="check"><input type="checkbox" name="confirmed" required>Saya sudah memeriksa bahwa pembayaran ${money(total)} berhasil.</label>`;
     return;
   }
   const amounts=[total,...[20000,50000,100000,200000,500000,1000000].filter(n=>n>total).slice(0,2)];
   $('#paymentFields').innerHTML=field('Uang diterima (Rp)','paid',total===0?'0':'','inputmode="numeric" placeholder="0" maxlength="17" required')+
     '<div class="choices" id="amounts">'+amounts.map((n,i)=>`<button type="button" data-val="${n}">${i?money(n):'Uang pas'}</button>`).join('')+
     '</div><div class="row"><span>Kembalian</span><b id="change">Rp0</b></div>';
   const input=$('[name=paid]');
   input.oninput=()=>{
     const value=input.value.replace(/\D/g,'');
     input.value=value?Number(value).toLocaleString('id-ID'):'';
     $('#change').textContent=money(Math.max(0,Number(value)-total));
     $('.error').hidden=true;
   };
   $('#amounts').onclick=e=>{if(e.target.dataset.val){input.value=e.target.dataset.val;input.oninput()}};
   input.focus();
 }
 $('#methods').onclick=e=>{if(e.target.matches('button')){method=e.target.textContent;update()}};
 update();
}
$('#pay').onclick=pay;
const saleNo=r=>'#'+String(r.id).padStart(5,'0');
const row=(label,value,cls='')=>`<div class="row ${cls}"><span>${label}</span><strong>${value}</strong></div>`;
function showReceipt(r,success=false){
 modal(success?'Pembayaran berhasil':'Detail transaksi',`
  <section class="receipt">
    <h3>Kopiku</h3><p>${saleNo(r)} · ${new Date(r.created).toLocaleString('id-ID')}</p>
    <p>${esc(r.customer||'Pelanggan Umum')} · ${r.service}${r.table?' · Meja '+esc(r.table):''}</p>
    <p>${r.cashier?'Petugas · '+esc(r.cashier):'Transaksi sebelum sistem akun'}</p><hr>
    ${r.items.map(i=>row(esc(i.name)+`<small>${i.qty} × ${money(i.price)}</small>`,money(i.qty*i.price))).join('')}
    <hr>${row('Subtotal',money(r.subtotal))}
    ${r.discount?row('Diskon ('+r.percent+'%)','−'+money(r.discount)):''}
    ${row('Total',money(r.total),'total')}
    ${row(r.method,money(r.paid))}
    ${r.method==='Tunai'?row('Kembalian',money(r.change)):''}<hr><p>Terima kasih!</p>
  </section><div class="actions"><button type="button" class="secondary" id="print">${icon('print')} Cetak Struk</button>
  <button type="button" class="primary" id="done">Selesai</button></div>`);
 $('#print').onclick=()=>window.print();
 $('#done').onclick=()=>dialog.close();
}
const titles={report:'Laporan penjualan',history:'Riwayat transaksi',manage:'Kelola menu'};
const ws=$('#workspace');
function showPage(view){
 if(!session || (session.user.role!=='owner' && !['pos','history'].includes(view))) return;
 clearTimeout(toastTimer);
 $('#toast').hidden=true;
 currentView=view;
 document.querySelectorAll('nav button').forEach(b=>{
   if(b.dataset.view===view) b.setAttribute('aria-current','page');
   else b.removeAttribute('aria-current');
 });
 $('#pos').hidden=view!=='pos';
 $('#order').classList.remove('open');
 ws.hidden=view==='pos';
 ws.scrollTop=0;
 if(view==='pos'){
   ws.replaceChildren();
   return;
 }
 if(view==='users') return showUsers();
 ws.innerHTML=`<div class="section-head"><h2>${session.user.role==='cashier'?'Riwayat sesi ini':titles[view]}</h2>${view==='manage'?
   `<button class="primary" id="new">${icon('plus')}Tambah Menu</button>`:
   `<input type="date" aria-label="Tanggal" id="day" value="${salesDay}">`}</div><div id="content"></div>`;
 if(view==='manage') {
   $('#new').onclick=()=>editMenu();
   manage();
 }else{
   $('#day').onchange=e=>{salesDay=e.target.value||today();e.target.value=salesDay;loadSales()};
   loadSales();
 }
}
$('nav').onclick=e=>{
 const btn=e.target.closest('[data-view]');
 if(btn){salesDay=today();showPage(btn.dataset.view)}
};
async function loadSales(){
 const content=$('#content'), day=salesDay;
 content.innerHTML='<p>Memuat transaksi…</p>';
 try {
   const sales=await api((currentView==='report'?'report':'sales')+'?date='+encodeURIComponent(day));
   if(!content.isConnected || day!==salesDay) return;
   if(!sales.length){content.innerHTML='<div class="panel blank-state">Belum ada transaksi pada tanggal ini.</div>';return}
   if(currentView==='history'){
     content.innerHTML='<section class="panel">'+sales.map((r,i)=>`<button class="list-row" data-sale="${i}">
       <span>${saleNo(r)}<small>${r.created.slice(11,16)}</small></span>
       <span class="grow">${esc(r.customer||'Pelanggan Umum')}<small>${r.service} · ${r.method} · ${esc(r.cashier||'Data lama')}</small></span>
       <b>${money(r.total)}</b>${icon('receipt')}</button>`).join('')+'</section>';
     content.onclick=e=>{const btn=e.target.closest('[data-sale]');if(btn) showReceipt(sales[+btn.dataset.sale])};
   }else{
     content.onclick=null;
     const methods={Tunai:0,QRIS:0,Kartu:0}, sold=new Map();
     let total=0,discount=0;
     for(const sale of sales){
       total+=sale.total;discount+=sale.discount;methods[sale.method]+=sale.total;
       for(const line of sale.items) sold.set(line.name,(sold.get(line.name)||0)+line.qty);
     }
     const stat=(k,v)=>`<div class="panel"><p>${k}</p><b>${v}</b></div>`;
     content.innerHTML=`<div class="stats">${stat('Penjualan setelah diskon',money(total))}${stat('Transaksi',sales.length)}${stat('Total diskon',money(discount))}</div>
       <section class="panel"><h3>Metode pembayaran</h3>${Object.entries(methods).map(([m,v])=>row(m,money(v),'list-row')).join('')}</section>
       <section class="panel"><h3>Menu terjual</h3>${[...sold].sort((a,b)=>b[1]-a[1]).map(([n,q])=>row(esc(n),q+' item','list-row')).join('')}</section>`;
   }
 } catch(err){content.textContent=errorText(err)}
}
function manage(){
 $('#content').innerHTML='<div class="panel">'+menu.map(p=>`<button class="list-row" data-id="${p.id}">
   ${photo(p.photo)}<span class="grow">${esc(p.name)}<small>${p.category} · ${p.available?'Tersedia':'Habis'}</small></span>
   <b>${money(p.price)}</b>${icon('edit')}</button>`).join('')+'</div>';
 $('#content').onclick=e=>{
   const btn=e.target.closest('[data-id]');
   if(btn) editMenu(menu.find(p=>p.id===+btn.dataset.id));
 };
}
function editMenu(p={name:'',category:'Kopi',price:'',photo:null,available:1}){
 const photos=['Es kopi susu','Cappuccino','Matcha','Croissant','Americano','Sandwich','Lemon tea','Cheesecake','Latte','Kentang','Cokelat','Nasi goreng','Espresso','Cookies','Stroberi','Spaghetti'];
 const types=Object.fromEntries(Object.keys(categories).slice(1).map(k=>[k,k]));
 modal(p.id?'Edit menu':'Tambah menu',
  field('Nama menu','name',p.name,'required maxlength="60" autofocus')+
  field('Harga (Rp)','price',p.price,'type="number" min="1" max="100000000" required')+
  select('Kategori','category',types,p.category)+
  select('Foto produk','photo',{...photos,'':'Tanpa foto'},String(p.photo??''))+
  `<label class="check"><input type="checkbox" name="available" ${p.available?'checked':''}>Tersedia untuk dijual</label>`,
  'Simpan',async data=>{
    await api('menu',{id:p.id,name:data.name,category:data.category,price:+data.price,photo:data.photo===''?null:+data.photo,available:!!data.available});
    await refreshMenu();
    manage();
    toast('Menu tersimpan');
  });
}
async function refreshMenu(){
 menu=await api('menu');
 const old=JSON.stringify(cart.items);
 cart.items=cart.items.flatMap(i=>{
   const p=menu.find(p=>p.id===i.id);
   return p?.available ? [{id:p.id,qty:i.qty,name:p.name,price:p.price}] : [];
 });
 if(old!==JSON.stringify(cart.items)) toast('Menu berubah. Periksa kembali pesanan.');
 drawCatalog();
 drawOrder();
}

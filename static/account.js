'use strict';

const loginForm = $('#signinForm');
const owner = () => session?.user.role === 'owner';
const channel = 'BroadcastChannel' in window ? new BroadcastChannel('kopiku-auth') : null;
$('#brandSlot').append($('.brand').cloneNode(true));
$('#retry').onclick = () => location.reload();

function lockScreen() {
  try { sessionStorage.removeItem('order'); } catch {}
  dialog.close();
  $('#pos').hidden = $('#workspace').hidden = $('nav').hidden = true;
  location.reload();
}

function finishSession() {
  channel?.postMessage('changed');
  lockScreen();
}

function showLogin(setup) {
  try { sessionStorage.removeItem('order'); } catch {}
  $('#authTitle').textContent = setup ? 'Buat akun pemilik' : 'Masuk ke kasir';
  $('#authHint').textContent = setup
    ? 'Masukkan kode awal dari terminal Kopiku. Buat kata sandi minimal 12 karakter.'
    : 'Gunakan akun pemilik atau kasir.';
  $('#setupField').hidden = $('#confirmField').hidden = !setup;
  const {username, password, code, repeat} = loginForm.elements;
  code.required = repeat.required = setup;
  code.disabled = repeat.disabled = !setup;
  password.autocomplete = setup ? 'new-password' : 'current-password';
  password.minLength = setup ? 12 : 1;
  $('#signIn').textContent = setup ? 'Buat akun dan masuk' : 'Masuk';
  $('#reveal').onchange = e => {
    password.type = repeat.type = e.target.checked ? 'text' : 'password';
  };
  loginForm.hidden = false;
  (setup ? code : username).focus();
  loginForm.onsubmit = async e => {
    e.preventDefault();
    const submit = $('#signIn');
    if (submit.disabled) return;
    submit.disabled = true;
    $('#loginError').hidden = true;
    try {
      if (setup && repeat.value !== password.value) throw new Error('Kata sandi belum sama.');
      const input = {username: username.value.trim(), password: password.value};
      if (setup) input.code = code.value.trim();
      await api(setup ? 'setup' : 'login', input);
      loginForm.reset();
      finishSession();
    } catch (err) {
      $('#loginError').hidden = false;
      $('#loginError').textContent = errorText(err);
      submit.disabled = false;
    }
  };
}

function accountDialog() {
  const name = esc(session.user.username);
  modal('Akun saya', `
    <div class="identity">${icon('user')}<div><b>${name}</b>
      <small>${owner() ? 'Pemilik' : 'Kasir · Diskon maksimal 10%'}</small></div></div>
    ${owner() ? '<button class="list-row" type="button" id="users">Kelola akun kasir '+icon('user')+'</button>' : ''}
    <button class="list-row" type="button" id="changePass">Ubah kata sandi ${icon('edit')}</button>
    <p class="note">Keluar akan menghapus keranjang di sesi ini.</p>`,
    'Keluar', async () => {
      await api('logout', {});
      finishSession();
    });
  if (owner()) $('#users').onclick = () => {dialog.close(); showPage('users')};
  $('#changePass').onclick = () => passwordDialog('self');
}
$('#account').onclick = accountDialog;

function passwordDialog(mode, cashier) {
  const self = mode === 'self';
  const create = mode === 'create';
  const title = self ? 'Ubah kata sandi' : create ? 'Tambah kasir' : 'Reset kata sandi';
  let body = '';
  if (self) body += field('Kata sandi saat ini', 'current', '', 'type="password" autocomplete="current-password" required');
  if (create) body += field('Nama pengguna', 'username', '', 'autocomplete="off" required minlength="3" maxlength="32" autofocus');
  if (cashier) body += '<p>Akun kasir <b>' + esc(cashier.username) + '</b></p>';
  const attrs = 'type="password" autocomplete="new-password" minlength="12" maxlength="128" required';
  body += field('Kata sandi baru (minimal 12 karakter)', 'password', '', attrs) +
          field('Ulangi kata sandi', 'repeat', '', attrs);
  if (!create) body += '<p class="note">Semua sesi akun ini akan berakhir. Masuk kembali dengan kata sandi baru.</p>';
  modal(title, body, 'Simpan', async data => {
    if (data.password !== data.repeat) throw new Error('Kata sandi belum sama.');
    if (self) {
      await api('password', {current:data.current, password:data.password});
      finishSession();
    } else {
      const account = create ? {action:'create',username:data.username} : {action:'reset',id:cashier.id};
      drawUsers(await api('users', {...account,password:data.password}));
      toast(create ? 'Akun kasir dibuat' : 'Kata sandi direset');
    }
  });
}

function drawUsers(users) {
  if (currentView !== 'users') return;
  const panel = $('#staff');
  panel.innerHTML = users.map((u,i) => `
    <div class="list-row staff-row">
      <div class="grow"><b>${esc(u.username)}</b><small>${u.active ? 'Aktif' : 'Nonaktif'}</small></div>
      <button class="secondary" data-reset="${i}">Reset sandi</button>
      <button class="secondary" data-toggle="${i}">${u.active?'Nonaktifkan':'Aktifkan'}</button>
    </div>`).join('') || '<p>Belum ada kasir. Pilih Tambah Kasir untuk membuat akun pertama.</p>';
  panel.onclick = e => {
    const {reset,toggle} = e.target.dataset;
    if (reset !== undefined) return passwordDialog('reset',users[reset]);
    if (toggle === undefined) return;
    const u = users[toggle];
    const verb = u.active ? 'Nonaktifkan' : 'Aktifkan';
    modal(verb+' kasir?', `<p class="wrap">${verb} akun <b>${esc(u.username)}</b>?
      ${u.active ? 'Semua sesinya akan berakhir. Riwayat transaksi tetap tersimpan.' : ''}</p>`,
      verb, async () => drawUsers(await api('users',{action:'status', id:u.id, active:!u.active})));
  };
}

async function showUsers() {
  $('#account').setAttribute('aria-current','page');
  ws.innerHTML = `<div class="section-head"><h2>Akun kasir</h2>
    <button class="primary" id="addCashier">${icon('plus')}Tambah Kasir</button></div>
    <section class="panel"><p class="note">Kasir bisa melayani transaksi, memberi diskon hingga 10%, serta melihat dan mencetak ulang struk selama sesi sendiri.</p>
    <div id="staff">Memuat akun…</div></section>`;
  $('#addCashier').onclick = () => passwordDialog('create');
  try { drawUsers(await api('users')); }
  catch (err) { if ($('#staff')) $('#staff').textContent = errorText(err); }
}

async function verifySession() {
  if (!session) return;
  try {
    const active = await api('session');
    if (active.csrf !== session.csrf) lockScreen();
  } catch { lockScreen(); }
}

async function start() {
  const state = await api('session');
  if (!state.user) return showLogin(state.setup);
  session = state;
  try {
    const stored = JSON.parse(sessionStorage.getItem('order'));
    if (stored?.session === session.user.session_id && Array.isArray(stored.cart?.items)) cart = stored.cart;
  } catch {}
  await refreshMenu();
  $('#accountLabel').textContent = owner() ? 'Pemilik' : 'Akun saya';
  $('#account').title = session.user.username;
  for (const tab of ['report','manage']) $('[data-view='+tab+']').hidden = !owner();
  $('#access').hidden = true;
  $('nav').hidden = false;
  showPage('pos');
  // GET session tidak memperpanjang batas waktu sesi tanpa aktivitas.
  setInterval(verifySession, 15000);
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) verifySession();
  });
}
if (channel) channel.onmessage = lockScreen;
window.addEventListener('pageshow', e => { if (e.persisted) lockScreen(); });
start().catch(err => {
  $('#authTitle').textContent = 'Kopiku belum bisa dibuka';
  $('#authHint').textContent = errorText(err);
  $('#retry').hidden = false;
});

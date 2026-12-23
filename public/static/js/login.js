import { $, kirim } from './inti.js';

const form = $('#masuk'), galat = $('.galat', form), tb = $('.tb', form);
$('#lihat').addEventListener('click', (e) => {
  const tampil = form.password.type === 'password';
  form.password.type = tampil ? 'text' : 'password';
  e.currentTarget.firstElementChild.className = `fa-solid ${tampil ? 'fa-eye-slash' : 'fa-eye'}`;
});
form.addEventListener('submit', async (e) => {
  e.preventDefault();
  if (tb.disabled) return;
  galat.hidden = true; tb.disabled = true; tb.classList.add('memuat');
  try {
    location.replace((await kirim('/api/masuk', { username: form.username.value, password: form.password.value })).tujuan);
  } catch (err) {
    galat.textContent = err.message; galat.hidden = false;
    tb.disabled = false; tb.classList.remove('memuat');
    form.password.select();
  }
});

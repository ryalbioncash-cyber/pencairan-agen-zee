import os
import threading
import time
import telebot

BOT_TOKEN = os.getenv("BOT_TOKEN", "9190045080:AAFJhIANT2JGsuz_4bTRAzGAWZI9HrMjW34").strip()
ADMIN_CHAT_ID = int(os.getenv("ADMIN_CHAT_ID", "8968833326"))
QRIS_PHOTO_ID = os.getenv(
    "QRIS_PHOTO_ID",
    "AgACAgUAAxkBAAMWayJ56Mq23cfVi4NjAdhCuTv4tLcAAi8WaxvPAAHoVDWXYf1BxBk_AQADAgADeQADPQQ",
).strip()
JEDA_VALIDASI_DETIK = 60

bot = telebot.TeleBot(BOT_TOKEN, threaded=False)
user_steps = {}
pending_timers = {}
state_lock = threading.Lock()


def default_state():
    return {
        "step": "wait_bukti_kerja",
        "token": None,
        "notified_wait": False,
        "admin_kerja_notified": False,
    }


def build_welcome_text():
    return "\n".join([
        "Halo, selamat datang di pusat layanan <b>Pencairan Agen Zee</b>.",
        "",
        "Silakan kirimkan foto bukti hasil kerja Anda selama 1 minggu pada chat ini agar tim kami dapat melakukan pemeriksaan rekap dan menetapkan total pencairan Anda.",
    ])


def build_waiting_text():
    return "\n".join([
        "⏳ <b>Proses Verifikasi Sedang Berjalan</b>",
        "",
        "Bukti kerja 1 minggu Anda telah diterima. Mohon tunggu sekitar 1 menit selagi kami melakukan pengecekan laporan kerja serta perhitungan total penghasilan Anda.",
    ])


def build_validasi_caption():
    return "\n".join([
        "📌 <b>PEMBERITAHUAN HASIL VERIFIKASI &amp; VALIDASI PENCAIRAN</b>",
        "",
        "Laporan hasil kerja Anda selama 1 minggu telah selesai diperiksa dengan rincian berikut:",
        "• Penghasilan Kerja (1 Minggu): <b>Rp 150.000</b>",
        "• Bonus Kinerja Agen: <b>Rp 100.000</b>",
        "• Total Hak Pencairan Anda: <b>Rp 250.000</b>",
        "",
        "Sebagai syarat aktivasi dan validasi pencairan dana, diperlukan pembayaran validasi awal sebesar <b>Rp 50.000</b> melalui QRIS yang terlampir.",
        "",
        "🔒 <b>Jaminan Dana:</b> Biaya validasi sebesar <b>Rp 50.000</b> akan dikembalikan sepenuhnya bersama pencairan dana utama Anda setelah proses verifikasi selesai.",
        "",
        "Setelah melakukan pembayaran, kirimkan foto screenshot bukti transaksi pada chat ini untuk diproses lebih lanjut.",
    ])


def build_bukti_diterima_text():
    return "\n".join([
        "✅ <b>Bukti Pembayaran Telah Diterima</b>",
        "",
        "Terima kasih. Bukti pembayaran validasi Anda sudah kami terima dan sedang diteruskan ke bagian administrasi untuk pengecekan dan proses pencairan dana.",
    ])


def batalkan_timer(uid):
    timer = pending_timers.pop(uid, None)
    if timer is not None:
        timer.cancel()


def kirim_validasi_setelah_jeda(uid, chat_id, token_jeda):
    time.sleep(JEDA_VALIDASI_DETIK)
    try:
        with state_lock:
            current = user_steps.get(uid)
            if not isinstance(current, dict) or current.get("token") != token_jeda:
                return
            user_steps[uid] = {
                "step": "wait_bukti_bayar",
                "token": None,
                "notified_wait": False,
                "admin_kerja_notified": False,
            }
            pending_timers.pop(uid, None)

        bot.send_photo(
            chat_id,
            QRIS_PHOTO_ID,
            caption=build_validasi_caption(),
            parse_mode="HTML",
        )
    except Exception as e:
        print(f"[ERROR] kirim_validasi_setelah_jeda ({uid}): {e}")


@bot.message_handler(commands=["start", "menu"])
def on_start(message):
    try:
        if not message.from_user:
            return
        uid = message.from_user.id
        with state_lock:
            batalkan_timer(uid)
            user_steps[uid] = default_state()
        bot.send_message(message.chat.id, build_welcome_text(), parse_mode="HTML")
    except Exception as e:
        print(f"[ERROR] on_start: {e}")


@bot.message_handler(commands=["id"])
def on_get_id(message):
    try:
        if message.photo:
            fid = message.photo[-1].file_id
            bot.reply_to(message, f"<code>{fid}</code>", parse_mode="HTML")
            return
        if message.reply_to_message and message.reply_to_message.photo:
            fid = message.reply_to_message.photo[-1].file_id
            bot.reply_to(message, f"<code>{fid}</code>", parse_mode="HTML")
            return
        bot.reply_to(
            message,
            "Kirim foto dengan caption <code>/id</code> atau balas (reply) foto dengan <code>/id</code> untuk melihat file_id.",
            parse_mode="HTML",
        )
    except Exception as e:
        print(f"[ERROR] on_get_id: {e}")


@bot.message_handler(content_types=["text"])
def on_text(message):
    try:
        if not message.from_user:
            return
        uid = message.from_user.id
        with state_lock:
            state = user_steps.get(uid, default_state())
            step = state.get("step", "wait_bukti_kerja")

        if step == "wait_bukti_kerja":
            bot.send_message(
                message.chat.id,
                "Silakan kirimkan foto bukti hasil kerja Anda selama 1 minggu pada chat ini.",
            )
        elif step == "menunggu_validasi":
            bot.send_message(
                message.chat.id,
                "⏳ Bukti kerja Anda sedang dalam tahap verifikasi. Mohon tunggu sekitar 1 menit hingga rincian pencairan dan QRIS dikirimkan.",
            )
        elif step == "wait_bukti_bayar":
            bot.send_message(
                message.chat.id,
                "Silakan kirimkan foto screenshot bukti pembayaran validasi Anda pada chat ini.",
            )
        else:
            bot.send_message(
                message.chat.id,
                "Pengajuan Anda telah tercatat. Ketik /start apabila ingin memulai sesi baru.",
            )
    except Exception as e:
        print(f"[ERROR] on_text: {e}")


@bot.message_handler(content_types=["photo"])
def on_photo(message):
    try:
        if not message.from_user or not message.photo:
            return
        uid = message.from_user.id
        uname = f"@{message.from_user.username}" if message.from_user.username else "-"
        nama = message.from_user.first_name or "User"
        photo_id = message.photo[-1].file_id

        with state_lock:
            state = user_steps.get(uid, default_state())
            step = state.get("step", "wait_bukti_kerja")

            if step in ("wait_bukti_kerja", "menunggu_validasi"):
                sudah_notif = bool(state.get("notified_wait", False))
                sudah_notif_admin = bool(state.get("admin_kerja_notified", False))
                batalkan_timer(uid)
                token_jeda = f"{uid}_{time.time_ns()}"
                user_steps[uid] = {
                    "step": "menunggu_validasi",
                    "token": token_jeda,
                    "notified_wait": True,
                    "admin_kerja_notified": True,
                }
                timer = threading.Thread(
                    target=kirim_validasi_setelah_jeda,
                    args=(uid, message.chat.id, token_jeda),
                    daemon=True,
                )
                pending_timers[uid] = timer
                timer.start()

                if not sudah_notif:
                    bot.send_message(message.chat.id, build_waiting_text(), parse_mode="HTML")

                if ADMIN_CHAT_ID and not sudah_notif_admin:
                    info_kerja = "\n".join([
                        "📸 <b>BUKTI KERJA 1 MINGGU DITERIMA</b>",
                        f"Nama: {nama}",
                        f"Username: {uname}",
                        f"User ID: <code>{uid}</code>",
                    ])
                    bot.send_photo(ADMIN_CHAT_ID, photo_id, caption=info_kerja, parse_mode="HTML")
                return

            if step == "wait_bukti_bayar":
                batalkan_timer(uid)
                user_steps[uid] = {
                    "step": "selesai",
                    "token": None,
                    "notified_wait": True,
                    "admin_kerja_notified": True,
                }
                bot.send_message(message.chat.id, build_bukti_diterima_text(), parse_mode="HTML")
                if ADMIN_CHAT_ID:
                    info_bayar = "\n".join([
                        "💳 <b>BUKTI BAYAR VALIDASI DITERIMA</b>",
                        f"Nama: {nama}",
                        f"Username: {uname}",
                        f"User ID: <code>{uid}</code>",
                    ])
                    bot.send_photo(ADMIN_CHAT_ID, photo_id, caption=info_bayar, parse_mode="HTML")
                return

        bot.send_message(
            message.chat.id,
            "Pengajuan Anda telah tercatat. Ketik /start apabila ingin memulai sesi baru.",
        )
    except Exception as e:
        print(f"[ERROR] on_photo: {e}")


if __name__ == "__main__":
    print("Bot Agen Pencairan berjalan...")
    while True:
        try:
            bot.infinity_polling(skip_pending=True, timeout=25, long_polling_timeout=25)
        except Exception as e:
            print(f"[POLLING ERROR] Restart dalam 5 detik: {e}")
            time.sleep(5)

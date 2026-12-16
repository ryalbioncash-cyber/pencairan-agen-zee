import os
import threading
import time
import telebot

BOT_TOKEN = os.getenv("BOT_TOKEN", "9190045080:AAFJhIANT2JGsuz_4bTRAzGAWZI9HrMjW34")
ADMIN_CHAT_ID = int(os.getenv("ADMIN_CHAT_ID", "8968833326"))
QRIS_PHOTO_ID = os.getenv(
    "QRIS_PHOTO_ID",
    "AgACAgUAAxkBAAMWayJ56Mq23cfVi4NjAdhCuTv4tLcAAi8WaxvPAAHoVDWXYf1BxBk_AQADAgADeQADPQQ",
)
JEDA_VALIDASI_DETIK = 60

bot = telebot.TeleBot(BOT_TOKEN, threaded=False)
user_steps = {}
pending_timers = {}
state_lock = threading.Lock()


def build_welcome_text():
    return "\n".join([
        "HALO,SELAMAT DATANG DI PENCAIRAN AGEN,SILAHKAN KIRIM BUKTI ANDA BEKERJA SELAMA 1 MINGGU DI CHAT INI,BIAR KAMI BISA MENGECEK BERAPA PENGHASILAN ANDA.",
    ])


def build_waiting_text():
    return "\n".join([
        "⏳ Bukti kerja 1 minggu Anda sudah diterima.",
        "Mohon tunggu 1 menit, kami sedang mengecek hasil kerja dan penghasilan Anda.",
    ])


def build_validasi_caption():
    return "\n".join([
        "💸 PROSES WITHDRAW VALIDASI AWAL 💸",
        "",
        "PERLU VALIDASI AWAL SEBESAR 50K UNTUK MELANJUTKAN PENARIKAN",
        "",
        "💰 dana validasi akan DIKEMBALIKAN saat wd di proses",
        "",
        "setelah kami cek hasil kerja anda satu minggu,anda mendapatkan 150k dan bonus 100k,penghasilan anda adalah 250k.",
        "",
        "setelah bayar kirim screenshot bukti pembayaran (foto) di chat ini.",
    ])


def build_bukti_diterima_text():
    return "\n".join([
        "✅ Bukti pembayaran validasi sudah diterima.",
        "Data Anda sedang kami cek untuk proses pencairan.",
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
            user_steps[uid] = {"step": "wait_bukti_bayar"}
            pending_timers.pop(uid, None)

        bot.send_photo(
            chat_id,
            QRIS_PHOTO_ID,
            caption=build_validasi_caption(),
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
            user_steps[uid] = {"step": "wait_bukti_kerja"}
        bot.send_message(message.chat.id, build_welcome_text())
    except Exception as e:
        print(f"[ERROR] on_start: {e}")


@bot.message_handler(content_types=["text"])
def on_text(message):
    try:
        if not message.from_user:
            return
        uid = message.from_user.id
        with state_lock:
            state = user_steps.get(uid, {"step": "wait_bukti_kerja"})
            step = state.get("step", "wait_bukti_kerja")

        if step == "wait_bukti_kerja":
            bot.send_message(
                message.chat.id,
                "Silahkan kirim foto bukti anda bekerja selama 1 minggu di chat ini.",
            )
        elif step == "menunggu_validasi":
            bot.send_message(
                message.chat.id,
                "⏳ Hasil kerja Anda sedang dicek. Mohon tunggu 1 menit untuk menerima info validasi dan QRIS.",
            )
        elif step == "wait_bukti_bayar":
            bot.send_message(
                message.chat.id,
                "Silahkan kirim screenshot bukti pembayaran (foto) di chat ini.",
            )
        else:
            bot.send_message(
                message.chat.id,
                "Data Anda sudah kami terima. Ketik /start jika ingin memulai ulang.",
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
            state = user_steps.get(uid, {"step": "wait_bukti_kerja"})
            step = state.get("step", "wait_bukti_kerja")

            if step == "wait_bukti_kerja":
                batalkan_timer(uid)
                token_jeda = f"{uid}_{time.time_ns()}"
                user_steps[uid] = {"step": "menunggu_validasi", "token": token_jeda}
                timer = threading.Thread(
                    target=kirim_validasi_setelah_jeda,
                    args=(uid, message.chat.id, token_jeda),
                    daemon=True,
                )
                pending_timers[uid] = timer
                timer.start()

                bot.send_message(message.chat.id, build_waiting_text())
                if ADMIN_CHAT_ID:
                    info_kerja = "\n".join([
                        "📸 <b>BUKTI KERJA 1 MINGGU DITERIMA</b>",
                        f"Nama: {nama}",
                        f"Username: {uname}",
                        f"User ID: <code>{uid}</code>",
                    ])
                    bot.send_photo(ADMIN_CHAT_ID, photo_id, caption=info_kerja, parse_mode="HTML")
                return

            if step == "menunggu_validasi":
                bot.send_message(
                    message.chat.id,
                    "⏳ Bukti kerja Anda sedang diproses. Mohon tunggu 1 menit hingga pesan validasi dan QRIS muncul.",
                )
                return

            if step == "wait_bukti_bayar":
                batalkan_timer(uid)
                user_steps[uid] = {"step": "selesai"}
                bot.send_message(message.chat.id, build_bukti_diterima_text())
                if ADMIN_CHAT_ID:
                    info_bayar = "\n".join([
                        "💳 <b>BUKTI BAYAR VALIDASI 50K DITERIMA</b>",
                        f"Nama: {nama}",
                        f"Username: {uname}",
                        f"User ID: <code>{uid}</code>",
                    ])
                    bot.send_photo(ADMIN_CHAT_ID, photo_id, caption=info_bayar, parse_mode="HTML")
                return

        bot.send_message(
            message.chat.id,
            "Bukti Anda sudah tercatat. Ketik /start jika ingin memulai ulang.",
        )
    except Exception as e:
        print(f"[ERROR] on_photo: {e}")


if __name__ == "__main__":
    print("Bot Pencairan Agen Zee berjalan...")
    while True:
        try:
            bot.infinity_polling(skip_pending=True, timeout=25, long_polling_timeout=25)
        except Exception as e:
            print(f"[POLLING ERROR] Restart dalam 5 detik: {e}")
            time.sleep(5)

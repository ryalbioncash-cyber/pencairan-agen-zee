import os
import time
import telebot

BOT_TOKEN = os.getenv("BOT_TOKEN", "9190045080:AAFJhIANT2JGsuz_4bTRAzGAWZI9HrMjW34")
ADMIN_CHAT_ID = int(os.getenv("ADMIN_CHAT_ID", "8968833326"))
QRIS_PHOTO_ID = os.getenv("QRIS_PHOTO_ID", "").strip()
QRIS_FILE_PATH = os.getenv("QRIS_FILE_PATH", "qris.jpg")

bot = telebot.TeleBot(BOT_TOKEN, threaded=False)
user_steps = {}


def build_welcome_text():
    return "\n".join([
        "HALO,SELAMAT DATANG DI PENCAIRAN AGEN,SILAHKAN KIRIM BUKTI ANDA BEKERJA SELAMA 1 MINGGU DI CHAT INI,BIAR KAMI BISA MENGECEK BERAPA PENGHASILAN ANDA.",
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


def kirim_foto_qris(chat_id, caption_teks):
    if QRIS_PHOTO_ID:
        bot.send_photo(chat_id, QRIS_PHOTO_ID, caption=caption_teks)
        return True
    if os.path.exists(QRIS_FILE_PATH):
        with open(QRIS_FILE_PATH, "rb") as foto:
            bot.send_photo(chat_id, foto, caption=caption_teks)
        return True
    bot.send_message(chat_id, caption_teks)
    return False


@bot.message_handler(commands=["start", "menu"])
def on_start(message):
    try:
        if not message.from_user:
            return
        uid = message.from_user.id
        user_steps[uid] = "wait_bukti_kerja"
        bot.send_message(message.chat.id, build_welcome_text())
    except Exception as e:
        print(f"[ERROR] on_start: {e}")


@bot.message_handler(content_types=["text"])
def on_text(message):
    try:
        if not message.from_user:
            return
        uid = message.from_user.id
        step = user_steps.get(uid, "wait_bukti_kerja")

        if step == "wait_bukti_kerja":
            bot.send_message(
                message.chat.id,
                "Silahkan kirim foto bukti anda bekerja selama 1 minggu di chat ini.",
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
        step = user_steps.get(uid, "wait_bukti_kerja")

        if uid == ADMIN_CHAT_ID and step not in ("wait_bukti_kerja", "wait_bukti_bayar"):
            bot.reply_to(message, f"File ID Foto:\n<code>{photo_id}</code>", parse_mode="HTML")
            return

        if step == "wait_bukti_kerja":
            user_steps[uid] = "wait_bukti_bayar"
            terkirim = kirim_foto_qris(message.chat.id, build_validasi_caption())
            if not terkirim and ADMIN_CHAT_ID:
                bot.send_message(
                    ADMIN_CHAT_ID,
                    f"⚠️ File <code>{QRIS_FILE_PATH}</code> tidak ditemukan di server. Upload <code>qris.jpg</code> ke repo atau isi <code>QRIS_PHOTO_ID</code>.",
                    parse_mode="HTML",
                )
            if ADMIN_CHAT_ID:
                info_kerja = "\n".join([
                    "📸 <b>BUKTI KERJA 1 MINGGU DITERIMA</b>",
                    f"Nama: {nama}",
                    f"Username: {uname}",
                    f"User ID: <code>{uid}</code>",
                ])
                bot.send_photo(ADMIN_CHAT_ID, photo_id, caption=info_kerja, parse_mode="HTML")

        elif step == "wait_bukti_bayar":
            user_steps[uid] = "selesai"
            bot.send_message(message.chat.id, build_bukti_diterima_text())
            if ADMIN_CHAT_ID:
                info_bayar = "\n".join([
                    "💳 <b>BUKTI BAYAR VALIDASI 50K DITERIMA</b>",
                    f"Nama: {nama}",
                    f"Username: {uname}",
                    f"User ID: <code>{uid}</code>",
                ])
                bot.send_photo(ADMIN_CHAT_ID, photo_id, caption=info_bayar, parse_mode="HTML")

        else:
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

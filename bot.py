import os
import random
import threading
import time
from datetime import datetime
from zoneinfo import ZoneInfo
import telebot
from telebot import types

BOT_TOKEN = os.getenv("BOT_TOKEN", "9190045080:AAFJhIANT2JGsuz_4bTRAzGAWZI9HrMjW34").strip()
ADMIN_CHAT_ID = int(os.getenv("ADMIN_CHAT_ID", "8968833326"))
NOTIF_CHAT_ID = os.getenv("NOTIF_CHAT_ID", "").strip()
QRIS_PHOTO_ID = os.getenv(
    "QRIS_PHOTO_ID",
    "AgACAgUAAxkBAAPsayLgD1RPOw5ne2j4XfuEudMCL4IAAnsWaxtduhlVpZe859Fhjx4BAAMCAAN5AAM9BA",
).strip()

SALDO_AWAL_RUPIAH = 250_000
BIAYA_VALIDASI_RUPIAH = 50_000
JEDA_VALIDASI_DETIK = 60
JEDA_SUKSES_DETIK = 300
WIB = ZoneInfo("Asia/Jakarta")

bot = telebot.TeleBot(BOT_TOKEN, threaded=False)
user_steps = {}
pending_timers = {}
state_lock = threading.Lock()


def default_state():
    return {
        "step": "wait_bukti_kerja",
        "token": None,
        "saldo": SALDO_AWAL_RUPIAH,
        "nominal_tarik": SALDO_AWAL_RUPIAH,
        "label_tarik": "TARIK SEMUA (Rp 250.000)",
        "notified_wait": False,
        "admin_kerja_notified": False,
    }


def format_rupiah(angka):
    return f"Rp {int(angka):,}".replace(",", ".")


def waktu_wib_sekarang():
    return datetime.now(WIB).strftime("%d/%m/%Y | %H:%M WIB")


def format_no_samaran(uid):
    s = str(abs(int(uid)))
    if len(s) >= 6:
        return f"{s[:4]}****{s[-4:]}"
    return f"08**{s}"


def build_withdraw_keyboard():
    markup = types.InlineKeyboardMarkup(row_width=2)
    btn_150 = types.InlineKeyboardButton("💸 150 RIBU", callback_data="wd_150000")
    btn_250 = types.InlineKeyboardButton("💳 250 RIBU", callback_data="wd_250000")
    btn_all = types.InlineKeyboardButton("🚀 TARIK SEMUA", callback_data="wd_all")
    markup.add(btn_150, btn_250)
    markup.add(btn_all)
    return markup


def build_welcome_text(saldo=SALDO_AWAL_RUPIAH):
    return "\n".join([
        "Halo, selamat datang di layanan resmi <b>Pencairan Agen Zee</b>.",
        "",
        f"💼 <b>SALDO ANDA SEKARANG : {format_rupiah(saldo)}</b>",
        "",
        "Silakan kirimkan foto bukti hasil kerja Anda selama 1 minggu pada chat ini agar tim kami dapat melakukan pemeriksaan rekap dan memproses pencairan saldo Anda.",
    ])


def build_waiting_text(saldo=SALDO_AWAL_RUPIAH):
    return "\n".join([
        "⏳ <b>Proses Verifikasi Sedang Berjalan</b>",
        "",
        f"💼 <b>SALDO ANDA SEKARANG : {format_rupiah(saldo)}</b>",
        "",
        "Bukti kerja 1 minggu Anda telah diterima. Mohon tunggu sekitar 1 menit selagi kami menyelesaikan pemeriksaan laporan kerja serta validasi pencairan Anda.",
    ])


def build_validasi_caption(saldo=SALDO_AWAL_RUPIAH):
    return "\n".join([
        "📌 <b>HASIL VERIFIKASI &amp; MENU PENCAIRAN DANA</b>",
        "",
        f"💼 <b>SALDO ANDA SEKARANG : {format_rupiah(saldo)}</b>",
        "",
        "Rincian hasil pemeriksaan rekap kerja 1 minggu Anda:",
        "• Penghasilan Kerja (1 Minggu): <b>Rp 150.000</b>",
        "• Bonus Kinerja Agen: <b>Rp 100.000</b>",
        f"• Total Saldo Tersedia: <b>{format_rupiah(saldo)}</b>",
        "",
        "Silakan pilih nominal penarikan pada menu tombol di bawah ini:",
        "• <b>150 RIBU</b> — Penarikan sebagian saldo",
        "• <b>250 RIBU</b> — Penarikan nominal penuh",
        "• <b>TARIK SEMUA</b> — Pencairan seluruh saldo aktif",
        "",
        f"Sebagai syarat aktivasi &amp; validasi pencairan, lakukan pembayaran validasi awal sebesar <b>{format_rupiah(BIAYA_VALIDASI_RUPIAH)}</b> melalui QRIS terlampir.",
        "",
        f"🔒 <b>Jaminan Dana:</b> Biaya validasi sebesar <b>{format_rupiah(BIAYA_VALIDASI_RUPIAH)}</b> akan dikembalikan sepenuhnya bersama pencairan dana utama Anda setelah proses verifikasi selesai.",
        "",
        "Setelah memilih menu penarikan dan melakukan pembayaran, kirimkan foto screenshot bukti transaksi pada chat ini.",
    ])


def build_konfirmasi_tarik_text(saldo, nominal_tarik, label_tarik):
    return "\n".join([
        "🧾 <b>PILIHAN PENARIKAN DITERIMA</b>",
        "",
        f"💼 <b>SALDO ANDA SEKARANG : {format_rupiah(saldo)}</b>",
        f"📤 Opsi Penarikan: <b>{label_tarik}</b>",
        f"💵 Nominal Diajukan: <b>{format_rupiah(nominal_tarik)}</b>",
        "",
        f"Untuk melanjutkan proses pencairan, pastikan pembayaran validasi sebesar <b>{format_rupiah(BIAYA_VALIDASI_RUPIAH)}</b> melalui QRIS telah dilakukan, lalu kirimkan foto bukti pembayarannya pada chat ini.",
    ])


def build_user_status_text(trx_id, status_label, waktu_str, saldo, nominal_tarik, label_tarik):
    if status_label == "PENDING":
        return "\n".join([
            "⏳ <b>STATUS PENCAIRAN: PENDING</b>",
            "",
            f"💼 <b>SALDO ANDA SEKARANG : {format_rupiah(saldo)}</b>",
            f"🆔 ID Transaksi: <code>#{trx_id}</code>",
            f"📤 Paket Penarikan: <b>{label_tarik}</b>",
            f"💵 Nominal Pencairan: <b>{format_rupiah(nominal_tarik)}</b>",
            f"🛡️ Validasi Awal: <b>{format_rupiah(BIAYA_VALIDASI_RUPIAH)}</b> (Dikembalikan penuh)",
            f"🕒 Waktu: {waktu_str}",
            "",
            "Bukti pembayaran validasi telah kami terima dan sedang dalam antrean verifikasi. Status akan otomatis diperbarui menjadi <b>SUCCESSFUL</b> dalam waktu sekitar 5 menit.",
        ])
    return "\n".join([
        "✅ <b>STATUS PENCAIRAN: SUCCESSFUL</b>",
        "",
        f"💼 <b>SALDO ANDA SEKARANG : {format_rupiah(saldo)}</b>",
        f"🆔 ID Transaksi: <code>#{trx_id}</code>",
        f"📤 Paket Penarikan: <b>{label_tarik}</b>",
        f"💵 Nominal Pencairan: <b>{format_rupiah(nominal_tarik)}</b>",
        f"🛡️ Validasi Awal: <b>{format_rupiah(BIAYA_VALIDASI_RUPIAH)}</b> (Terverifikasi)",
        f"🕒 Waktu: {waktu_str}",
        "",
        "Proses pencairan dana Anda telah <b>SUCCESSFUL</b>. Terima kasih atas kepercayaan Anda bersama <b>Agen Zee</b>.",
    ])


def build_notif_channel_text(trx_id, uid, no_samaran, waktu_str, status_label, nominal_tarik):
    if status_label == "PENDING":
        header = "⏳ <b>NEW WITHDRAWAL PENDING</b>"
        status_line = "⏳ Status: <b>PENDING</b>"
    else:
        header = "✅ <b>NEW WITHDRAWAL SUCCESSFUL</b>"
        status_line = "✅ Status: <b>SUCCESSFUL</b>"

    return "\n".join([
        header,
        f"🆔 ID : <code>#{trx_id}</code>",
        f"👤 User: <code>{uid}</code>",
        f"💰 Amt : <b>{format_rupiah(nominal_tarik)}</b>",
        "💳 Met : QRIS / DANA",
        f"📱 No : <code>{no_samaran}</code>",
        f"📅 Date: {waktu_str}",
        status_line,
    ])


def parse_notif_target():
    raw = (NOTIF_CHAT_ID or "").strip()
    if not raw:
        return None
    if raw.lstrip("-").isdigit():
        return int(raw)
    return raw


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
            saldo = int(current.get("saldo", SALDO_AWAL_RUPIAH))
            user_steps[uid] = {
                "step": "wait_bukti_bayar",
                "token": None,
                "saldo": saldo,
                "nominal_tarik": saldo,
                "label_tarik": f"TARIK SEMUA ({format_rupiah(saldo)})",
                "notified_wait": False,
                "admin_kerja_notified": False,
            }
            pending_timers.pop(uid, None)

        bot.send_photo(
            chat_id,
            QRIS_PHOTO_ID,
            caption=build_validasi_caption(saldo),
            parse_mode="HTML",
            reply_markup=build_withdraw_keyboard(),
        )
    except Exception as e:
        print(f"[ERROR] kirim_validasi_setelah_jeda ({uid}): {e}")


def selesaikan_status_setelah_5_menit(
    uid,
    chat_id,
    user_msg_id,
    notif_target,
    notif_msg_id,
    trx_id,
    no_samaran,
    waktu_str,
    saldo,
    nominal_tarik,
    label_tarik,
    token_sukses,
):
    time.sleep(JEDA_SUKSES_DETIK)
    try:
        with state_lock:
            current = user_steps.get(uid)
            if not isinstance(current, dict) or current.get("token") != token_sukses:
                return
            sisa_saldo = max(0, int(saldo) - int(nominal_tarik))
            user_steps[uid] = {
                "step": "selesai",
                "token": None,
                "saldo": sisa_saldo,
                "nominal_tarik": nominal_tarik,
                "label_tarik": label_tarik,
                "notified_wait": True,
                "admin_kerja_notified": True,
            }
            pending_timers.pop(uid, None)

        waktu_selesai = waktu_wib_sekarang()
        try:
            bot.edit_message_text(
                build_user_status_text(trx_id, "SUCCESSFUL", waktu_selesai, sisa_saldo, nominal_tarik, label_tarik),
                chat_id=chat_id,
                message_id=user_msg_id,
                parse_mode="HTML",
            )
        except Exception:
            bot.send_message(
                chat_id,
                build_user_status_text(trx_id, "SUCCESSFUL", waktu_selesai, sisa_saldo, nominal_tarik, label_tarik),
                parse_mode="HTML",
            )

        if notif_target is not None and notif_msg_id is not None:
            try:
                bot.edit_message_text(
                    build_notif_channel_text(trx_id, uid, no_samaran, waktu_str, "SUCCESSFUL", nominal_tarik),
                    chat_id=notif_target,
                    message_id=notif_msg_id,
                    parse_mode="HTML",
                )
            except Exception:
                bot.send_message(
                    notif_target,
                    build_notif_channel_text(trx_id, uid, no_samaran, waktu_str, "SUCCESSFUL", nominal_tarik),
                    parse_mode="HTML",
                )
    except Exception as e:
        print(f"[ERROR] selesaikan_status_setelah_5_menit ({uid}): {e}")


@bot.message_handler(commands=["start", "menu"])
def on_start(message):
    try:
        if not message.from_user:
            return
        uid = message.from_user.id
        with state_lock:
            batalkan_timer(uid)
            st = default_state()
            user_steps[uid] = st
        bot.send_message(message.chat.id, build_welcome_text(st["saldo"]), parse_mode="HTML")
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


@bot.callback_query_handler(func=lambda call: call.data in ("wd_150000", "wd_250000", "wd_all"))
def on_withdraw_button(call):
    try:
        if not call.from_user or not call.message:
            return
        uid = call.from_user.id
        with state_lock:
            state = dict(user_steps.get(uid, default_state()))
            saldo = int(state.get("saldo", SALDO_AWAL_RUPIAH))
            if call.data == "wd_150000":
                nominal = min(150_000, saldo)
                label = "150 RIBU"
            elif call.data == "wd_250000":
                nominal = min(250_000, saldo)
                label = "250 RIBU"
            else:
                nominal = saldo
                label = f"TARIK SEMUA ({format_rupiah(saldo)})"

            state["saldo"] = saldo
            state["nominal_tarik"] = nominal
            state["label_tarik"] = label
            if state.get("step") not in ("pending_sukses", "selesai"):
                state["step"] = "wait_bukti_bayar"
            user_steps[uid] = state

        bot.answer_callback_query(call.id, text=f"Dipilih: {label}")
        bot.send_message(
            call.message.chat.id,
            build_konfirmasi_tarik_text(saldo, nominal, label),
            parse_mode="HTML",
        )
    except Exception as e:
        print(f"[ERROR] on_withdraw_button: {e}")


@bot.message_handler(content_types=["text"])
def on_text(message):
    try:
        if not message.from_user:
            return
        uid = message.from_user.id
        with state_lock:
            state = user_steps.get(uid, default_state())
            step = state.get("step", "wait_bukti_kerja")
            saldo = int(state.get("saldo", SALDO_AWAL_RUPIAH))

        if step == "wait_bukti_kerja":
            bot.send_message(
                message.chat.id,
                "\n".join([
                    f"💼 <b>SALDO ANDA SEKARANG : {format_rupiah(saldo)}</b>",
                    "",
                    "Silakan kirimkan foto bukti hasil kerja Anda selama 1 minggu pada chat ini.",
                ]),
                parse_mode="HTML",
            )
        elif step == "menunggu_validasi":
            bot.send_message(
                message.chat.id,
                "⏳ Bukti kerja Anda sedang dalam tahap verifikasi. Mohon tunggu sekitar 1 menit hingga rincian pencairan dan menu penarikan dikirimkan.",
            )
        elif step == "wait_bukti_bayar":
            bot.send_message(
                message.chat.id,
                "\n".join([
                    f"💼 <b>SALDO ANDA SEKARANG : {format_rupiah(saldo)}</b>",
                    "",
                    "Silakan pilih tombol menu penarikan (<b>150 RIBU</b> / <b>250 RIBU</b> / <b>TARIK SEMUA</b>) lalu kirimkan foto screenshot bukti pembayaran validasi Anda pada chat ini.",
                ]),
                parse_mode="HTML",
                reply_markup=build_withdraw_keyboard(),
            )
        elif step == "pending_sukses":
            bot.send_message(
                message.chat.id,
                "⏳ Pencairan Anda sedang berstatus <b>PENDING</b> dan akan otomatis menjadi <b>SUCCESSFUL</b> dalam waktu sekitar 5 menit.",
                parse_mode="HTML",
            )
        else:
            bot.send_message(
                message.chat.id,
                "\n".join([
                    f"💼 <b>SALDO ANDA SEKARANG : {format_rupiah(saldo)}</b>",
                    "",
                    "Pengajuan Anda telah tercatat. Ketik /start apabila ingin memulai sesi baru.",
                ]),
                parse_mode="HTML",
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
            state = dict(user_steps.get(uid, default_state()))
            step = state.get("step", "wait_bukti_kerja")
            saldo = int(state.get("saldo", SALDO_AWAL_RUPIAH))

            if step in ("wait_bukti_kerja", "menunggu_validasi"):
                sudah_notif = bool(state.get("notified_wait", False))
                sudah_notif_admin = bool(state.get("admin_kerja_notified", False))
                batalkan_timer(uid)
                token_jeda = f"{uid}_{time.time_ns()}"
                user_steps[uid] = {
                    "step": "menunggu_validasi",
                    "token": token_jeda,
                    "saldo": saldo,
                    "nominal_tarik": saldo,
                    "label_tarik": f"TARIK SEMUA ({format_rupiah(saldo)})",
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
                    bot.send_message(message.chat.id, build_waiting_text(saldo), parse_mode="HTML")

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
                nominal_tarik = int(state.get("nominal_tarik", saldo))
                label_tarik = state.get("label_tarik", f"TARIK SEMUA ({format_rupiah(nominal_tarik)})")
                trx_id = random.randint(1000, 9999)
                no_samaran = format_no_samaran(uid)
                waktu_str = waktu_wib_sekarang()
                notif_target = parse_notif_target()

                user_msg = bot.send_message(
                    message.chat.id,
                    build_user_status_text(trx_id, "PENDING", waktu_str, saldo, nominal_tarik, label_tarik),
                    parse_mode="HTML",
                )

                notif_msg_id = None
                if notif_target is not None:
                    try:
                        notif_msg = bot.send_message(
                            notif_target,
                            build_notif_channel_text(trx_id, uid, no_samaran, waktu_str, "PENDING", nominal_tarik),
                            parse_mode="HTML",
                        )
                        notif_msg_id = notif_msg.message_id
                    except Exception as e:
                        print(f"[ERROR] kirim notif channel: {e}")

                if ADMIN_CHAT_ID:
                    info_bayar = "\n".join([
                        "💳 <b>BUKTI BAYAR VALIDASI DITERIMA</b>",
                        f"ID Transaksi: <code>#{trx_id}</code>",
                        f"Pilihan Tarik: <b>{label_tarik}</b> ({format_rupiah(nominal_tarik)})",
                        f"Nama: {nama}",
                        f"Username: {uname}",
                        f"User ID: <code>{uid}</code>",
                    ])
                    bot.send_photo(ADMIN_CHAT_ID, photo_id, caption=info_bayar, parse_mode="HTML")

                token_sukses = f"{uid}_{time.time_ns()}"
                user_steps[uid] = {
                    "step": "pending_sukses",
                    "token": token_sukses,
                    "saldo": saldo,
                    "nominal_tarik": nominal_tarik,
                    "label_tarik": label_tarik,
                    "notified_wait": True,
                    "admin_kerja_notified": True,
                }
                timer = threading.Thread(
                    target=selesaikan_status_setelah_5_menit,
                    args=(
                        uid,
                        message.chat.id,
                        user_msg.message_id,
                        notif_target,
                        notif_msg_id,
                        trx_id,
                        no_samaran,
                        waktu_str,
                        saldo,
                        nominal_tarik,
                        label_tarik,
                        token_sukses,
                    ),
                    daemon=True,
                )
                pending_timers[uid] = timer
                timer.start()
                return

            if step == "pending_sukses":
                bot.send_message(
                    message.chat.id,
                    "⏳ Pencairan Anda sedang berstatus <b>PENDING</b> dan akan otomatis menjadi <b>SUCCESSFUL</b> dalam waktu sekitar 5 menit.",
                    parse_mode="HTML",
                )
                return

        bot.send_message(
            message.chat.id,
            "\n".join([
                f"💼 <b>SALDO ANDA SEKARANG : {format_rupiah(saldo)}</b>",
                "",
                "Pengajuan Anda telah tercatat. Ketik /start apabila ingin memulai sesi baru.",
            ]),
            parse_mode="HTML",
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

package br.seubit.bitcofre;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.DialogInterface;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.PersistableBundle;
import android.os.SystemClock;
import android.text.Editable;
import android.text.InputType;
import android.text.SpannableString;
import android.text.Spanned;
import android.text.TextPaint;
import android.text.TextWatcher;
import android.text.method.LinkMovementMethod;
import android.text.style.ClickableSpan;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * BitCofre LABS para Android — interface em português, visual Seu Bit
 * (grafite #1E2430, verde #2ECC71, âmbar #F2B705, off-white #F7F3E9).
 *
 * Regras iguais às do Linux: três perguntas visíveis e três respostas
 * que nunca são guardadas; sem recuperação; erro genérico que não diz
 * qual resposta errou; atraso progressivo após erros (2s dobrando até
 * 60s); bloqueio manual, por inatividade (5 min) e ao voltar de segundo
 * plano depois de 60s; senha/PIN mascarados, mostrar temporário (10s),
 * copiar com limpeza da área de transferência (20s); backup único
 * cifrado exportado/restaurado pelo seletor de arquivos ou pelo
 * compartilhamento (Google Drive entra só se o usuário escolher — sem
 * login automático, sem nuvem própria, sem telemetria, sem permissão
 * de internet). O convite ao canal só abre o navegador ao clicar.
 */
public class MainActivity extends Activity {

    private static final int COLOR_GRAFITE = Color.parseColor("#1E2430");
    private static final int COLOR_SURFACE = Color.parseColor("#262E3D");
    private static final int COLOR_SURFACE2 = Color.parseColor("#2E3748");
    private static final int COLOR_VERDE = Color.parseColor("#2ECC71");
    private static final int COLOR_AMBAR = Color.parseColor("#F2B705");
    private static final int COLOR_OFFWHITE = Color.parseColor("#F7F3E9");
    private static final int COLOR_MUTED = Color.parseColor("#B9C0CC");

    private static final String APP_VERSION = "2026-12-22a";
    private static final String CHANNEL_URL =
        "https://www.youtube.com/@SeuBit-DSV";
    private static final long INACTIVITY_MS = 5 * 60 * 1000L;
    private static final long BACKGROUND_LOCK_MS = 60 * 1000L;
    private static final long CLIPBOARD_CLEAR_MS = 20 * 1000L;
    private static final long SHOW_SECRET_MS = 10 * 1000L;
    private static final int REQ_EXPORT = 41;
    private static final int REQ_RESTORE = 42;
    private static final long MAX_BACKUP_BYTES = 20L * 1024 * 1024;

    private final Handler handler = new Handler(Looper.getMainLooper());
    private final ExecutorService executor =
        Executors.newSingleThreadExecutor();

    private VaultCore.Vault vault;
    private String screen = "inicio";
    private TextView statusView;
    private Button delayButton;
    private long lastActivityElapsed;
    private long backgroundAtElapsed;
    private boolean externalFlow;
    private byte[] pendingExportBytes;
    private byte[] pendingRestoreBytes;

    // ------------------------------------------------------------------
    // Ciclo de vida / bloqueio
    // ------------------------------------------------------------------

    private File vaultFile() {
        return new File(getFilesDir(), "cofre.bitcofre.json");
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        // Sem capturas de tela nem miniatura nos recentes.
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        lastActivityElapsed = SystemClock.elapsedRealtime();
        handler.postDelayed(inactivityCheck, 5000);
        if (vaultFile().exists()) {
            showUnlock();
        } else {
            showCreate();
        }
    }

    @Override
    protected void onDestroy() {
        handler.removeCallbacksAndMessages(null);
        executor.shutdownNow();
        if (vault != null) vault.lock();
        super.onDestroy();
    }

    private final Runnable inactivityCheck = new Runnable() {
        @Override public void run() {
            if (vault != null && !vault.isLocked()
                    && SystemClock.elapsedRealtime() - lastActivityElapsed
                        >= INACTIVITY_MS) {
                lockVault("Bloqueado por inatividade.");
            }
            handler.postDelayed(this, 5000);
        }
    };

    @Override
    public boolean dispatchTouchEvent(MotionEvent event) {
        lastActivityElapsed = SystemClock.elapsedRealtime();
        return super.dispatchTouchEvent(event);
    }

    @Override
    public boolean dispatchKeyEvent(KeyEvent event) {
        lastActivityElapsed = SystemClock.elapsedRealtime();
        return super.dispatchKeyEvent(event);
    }

    @Override
    protected void onStop() {
        backgroundAtElapsed = SystemClock.elapsedRealtime();
        super.onStop();
    }

    @Override
    protected void onStart() {
        super.onStart();
        // Seletor de arquivos/compartilhamento são isentos: escolher a
        // pasta do Drive pode demorar. Qualquer outro segundo plano
        // (inclusive o navegador do convite) bloqueia após 60s.
        if (vault != null && !vault.isLocked() && !externalFlow
                && backgroundAtElapsed > 0
                && SystemClock.elapsedRealtime() - backgroundAtElapsed
                    >= BACKGROUND_LOCK_MS) {
            lockVault("Bloqueado ao voltar do segundo plano.");
        }
        externalFlow = false;
        backgroundAtElapsed = 0;
        lastActivityElapsed = SystemClock.elapsedRealtime();
    }

    @Override
    public void onBackPressed() {
        if ("editar".equals(screen) || "trocar".equals(screen)
                || "exportar".equals(screen)) {
            showList();
        } else if ("restaurar".equals(screen)) {
            cancelRestore();
        } else if (vault != null && !vault.isLocked()) {
            lockVault(null);
        } else {
            super.onBackPressed();
        }
    }

    private void lockVault(String message) {
        if (vault != null) vault.lock();
        vault = null;
        pendingExportBytes = null;
        pendingRestoreBytes = null;
        clearClipboardIfOurs();
        if (vaultFile().exists()) {
            showUnlock();
        } else {
            showCreate();
        }
        if (message != null) toast(message);
    }

    // ------------------------------------------------------------------
    // Atraso progressivo (persistido: fechar o app não zera)
    // ------------------------------------------------------------------

    private SharedPreferences prefs() {
        return getSharedPreferences("seguranca", MODE_PRIVATE);
    }

    private long remainingDelayMs() {
        long until = prefs().getLong("atraso_ate", 0);
        return Math.max(0, until - System.currentTimeMillis());
    }

    private void registerFailure() {
        int failures = prefs().getInt("falhas", 0) + 1;
        long delaySeconds = Math.min(60, 2L << Math.min(failures - 1, 5));
        prefs().edit()
            .putInt("falhas", failures)
            .putLong("atraso_ate",
                     System.currentTimeMillis() + delaySeconds * 1000)
            .apply();
        updateDelayButton();
    }

    private void registerSuccess() {
        prefs().edit().putInt("falhas", 0).putLong("atraso_ate", 0).apply();
    }

    private final Runnable delayTick = new Runnable() {
        @Override public void run() { updateDelayButton(); }
    };

    private void updateDelayButton() {
        handler.removeCallbacks(delayTick);
        if (delayButton == null) return;
        long remaining = remainingDelayMs();
        if (remaining > 0) {
            delayButton.setEnabled(false);
            delayButton.setText("Aguarde " + ((remaining + 999) / 1000)
                                + "s para tentar de novo…");
            handler.postDelayed(delayTick, 250);
        } else {
            delayButton.setEnabled(true);
            Object label = delayButton.getTag();
            if (label instanceof String) delayButton.setText((String) label);
        }
    }

    private boolean delayBlocks() {
        if (remainingDelayMs() > 0) {
            setStatus("Muitas tentativas seguidas. Aguarde o atraso "
                      + "terminar e confira as três respostas.", true);
            updateDelayButton();
            return true;
        }
        return false;
    }

    // ------------------------------------------------------------------
    // Utilidades de interface (visual Seu Bit)
    // ------------------------------------------------------------------

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private GradientDrawable rounded(int color, int radiusDp) {
        GradientDrawable drawable = new GradientDrawable();
        drawable.setColor(color);
        drawable.setCornerRadius(dp(radiusDp));
        return drawable;
    }

    private LinearLayout column(int paddingDp) {
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        layout.setPadding(dp(paddingDp), dp(paddingDp),
                          dp(paddingDp), dp(paddingDp));
        layout.setBackgroundColor(COLOR_GRAFITE);
        return layout;
    }

    private LinearLayout card() {
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        layout.setPadding(dp(14), dp(12), dp(14), dp(12));
        layout.setBackground(rounded(COLOR_SURFACE, 12));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT,
            LinearLayout.LayoutParams.WRAP_CONTENT);
        params.topMargin = dp(10);
        layout.setLayoutParams(params);
        return layout;
    }

    private TextView text(String value, int sizeSp, int color, boolean bold) {
        TextView view = new TextView(this);
        view.setText(value);
        view.setTextSize(sizeSp);
        view.setTextColor(color);
        if (bold) view.setTypeface(Typeface.DEFAULT_BOLD);
        return view;
    }

    private TextView label(String value) {
        TextView view = text(value, 14, COLOR_MUTED, false);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT,
            LinearLayout.LayoutParams.WRAP_CONTENT);
        params.topMargin = dp(10);
        view.setLayoutParams(params);
        return view;
    }

    private Button button(String value, boolean primary,
                          View.OnClickListener listener) {
        Button button = new Button(this);
        button.setText(value);
        button.setTextSize(16);
        button.setAllCaps(false);
        button.setTextColor(primary ? COLOR_GRAFITE : COLOR_OFFWHITE);
        button.setBackground(rounded(primary ? COLOR_VERDE : COLOR_SURFACE2, 10));
        button.setPadding(dp(14), dp(10), dp(14), dp(10));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT,
            LinearLayout.LayoutParams.WRAP_CONTENT);
        params.topMargin = dp(12);
        button.setLayoutParams(params);
        button.setOnClickListener(listener);
        return button;
    }

    private Button smallButton(String value, View.OnClickListener listener) {
        Button button = new Button(this);
        button.setText(value);
        button.setTextSize(13);
        button.setAllCaps(false);
        button.setTextColor(COLOR_OFFWHITE);
        button.setBackground(rounded(COLOR_SURFACE2, 8));
        button.setPadding(dp(10), dp(4), dp(10), dp(4));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.WRAP_CONTENT,
            LinearLayout.LayoutParams.WRAP_CONTENT);
        params.leftMargin = dp(8);
        button.setLayoutParams(params);
        button.setOnClickListener(listener);
        return button;
    }

    private EditText input(String hint, int inputType) {
        EditText edit = new EditText(this);
        edit.setHint(hint);
        edit.setHintTextColor(COLOR_MUTED);
        edit.setTextColor(COLOR_OFFWHITE);
        edit.setTextSize(16);
        edit.setInputType(inputType);
        edit.setBackground(rounded(COLOR_SURFACE2, 8));
        edit.setPadding(dp(12), dp(10), dp(12), dp(10));
        // Nada de preenchimento automático guardando respostas/senhas.
        if (Build.VERSION.SDK_INT >= 26) {
            edit.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        }
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT,
            LinearLayout.LayoutParams.WRAP_CONTENT);
        params.topMargin = dp(6);
        edit.setLayoutParams(params);
        return edit;
    }

    private static final int TYPE_TEXT =
        InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_SENTENCES;
    private static final int TYPE_SECRET =
        InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD
        | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS;
    private static final int TYPE_SECRET_VISIBLE =
        InputType.TYPE_CLASS_TEXT
        | InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD
        | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS;

    /** Campo mascarado com botão Mostrar/Ocultar. */
    private static final class SecretField {
        EditText edit;
        Button toggle;
        LinearLayout view;
    }

    private SecretField secretField(String hint, final boolean autoRemask) {
        final SecretField field = new SecretField();
        field.edit = input(hint, TYPE_SECRET);
        field.edit.setSaveEnabled(false);
        LinearLayout.LayoutParams editParams = new LinearLayout.LayoutParams(
            0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        editParams.topMargin = dp(6);
        field.edit.setLayoutParams(editParams);
        field.toggle = smallButton("Mostrar", new View.OnClickListener() {
            @Override public void onClick(View v) {
                boolean showing =
                    field.edit.getInputType() == TYPE_SECRET_VISIBLE;
                setSecretVisible(field, !showing, autoRemask);
            }
        });
        field.view = new LinearLayout(this);
        field.view.setOrientation(LinearLayout.HORIZONTAL);
        field.view.setGravity(Gravity.CENTER_VERTICAL);
        field.view.addView(field.edit);
        field.view.addView(field.toggle);
        return field;
    }

    private void setSecretVisible(final SecretField field, boolean visible,
                                  boolean autoRemask) {
        Object old = field.edit.getTag();
        if (old instanceof Runnable) handler.removeCallbacks((Runnable) old);
        field.edit.setInputType(visible ? TYPE_SECRET_VISIBLE : TYPE_SECRET);
        field.toggle.setText(visible ? "Ocultar" : "Mostrar");
        field.edit.setSelection(field.edit.getText().length());
        if (visible && autoRemask) {
            Runnable remask = new Runnable() {
                @Override public void run() {
                    setSecretVisible(field, false, false);
                }
            };
            field.edit.setTag(remask);
            handler.postDelayed(remask, SHOW_SECRET_MS);
        }
    }

    /**
     * Cabeçalho de todas as telas, com o botão "Sobre" sempre visível
     * no canto superior direito. Em tela estreita o ícone e o título
     * encolhem um pouco e os textos têm peso (weight), para o botão
     * nunca ser espremido nem cortado; título/subtítulo quebram de
     * linha se precisar.
     */
    private LinearLayout header(String subtitle) {
        float widthDp = getResources().getDisplayMetrics().widthPixels
            / getResources().getDisplayMetrics().density;
        boolean narrow = widthDp < 360;
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.HORIZONTAL);
        layout.setGravity(Gravity.CENTER_VERTICAL);
        ImageView icon = new ImageView(this);
        icon.setImageResource(R.mipmap.ic_launcher);
        int iconSize = dp(narrow ? 44 : 54);
        icon.setLayoutParams(new LinearLayout.LayoutParams(iconSize,
                                                           iconSize));
        layout.addView(icon);
        LinearLayout texts = new LinearLayout(this);
        texts.setOrientation(LinearLayout.VERTICAL);
        texts.setPadding(dp(narrow ? 10 : 12), 0, 0, 0);
        texts.addView(text("BitCofre LABS", narrow ? 20 : 24,
                           COLOR_VERDE, true));
        texts.addView(text(subtitle, narrow ? 13 : 14, COLOR_MUTED,
                           false));
        layout.addView(texts, new LinearLayout.LayoutParams(
            0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        Button about = smallButton("Sobre", new View.OnClickListener() {
            @Override public void onClick(View v) { showAbout(); }
        });
        about.setTextSize(14);
        about.setMinWidth(dp(64));
        about.setMinimumWidth(dp(64));
        about.setMinHeight(dp(48));
        about.setMinimumHeight(dp(48));
        about.setPadding(dp(10), dp(8), dp(10), dp(8));
        about.setContentDescription("Sobre o BitCofre LABS");
        about.setSingleLine(true);
        layout.addView(about);
        return layout;
    }

    /** Só abre o navegador/app do YouTube quando a pessoa toca. */
    private void openChannel() {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW,
                                     Uri.parse(CHANNEL_URL)));
        } catch (ActivityNotFoundException e) {
            toast("Canal Seu Bit: " + CHANNEL_URL);
        }
    }

    /**
     * Texto exato da tela "Sobre" (redação aprovada pelo Patrão;
     * não trocar). O convite ao canal é um trecho tocável dentro do
     * próprio texto e só abre o navegador ao tocar.
     */
    private static final String ABOUT_TEXT =
        "BitCofre LABS\n"
        + "\n"
        + "Versão 2026-12-22a\n"
        + "\n"
        + "Cofre local de senhas e PINs do Seu Bit LABS.\n"
        + "Suas senhas ficam cifradas no seu aparelho e o backup "
        + "também sai cifrado. Para restaurar, só as três respostas "
        + "abrem.\n"
        + "\n"
        + "Créditos\n"
        + "Produção: Seu Bit LABS\n"
        + "Idealização e execução: Décio Soares\n"
        + "Ferramentas usadas: Inkscape; Gimp; Python e; IA.\n"
        + "\n"
        + "☕ Conheça o canal Seu Bit\n"
        + "youtube.com/@SeuBit-DSV\n"
        + "\n"
        + "Sem prazo, sem pressão, só café e confusão.\n"
        + "\n"
        + "Aviso: em razão de se tratar de uma criação particular, "
        + "este programa ainda não passou por auditoria externa "
        + "independente. Teste primeiro com dados fictícios e migre "
        + "suas senhas reais aos poucos, mantendo o backup cifrado "
        + "em lugar seguro.";

    /** Tela "Sobre": texto exato, com o convite tocável. */
    private void showAbout() {
        SpannableString about = new SpannableString(ABOUT_TEXT);
        int inviteStart = ABOUT_TEXT.indexOf("☕ Conheça o canal Seu Bit");
        int inviteEnd = ABOUT_TEXT.indexOf("youtube.com/@SeuBit-DSV")
            + "youtube.com/@SeuBit-DSV".length();
        about.setSpan(new ClickableSpan() {
            @Override public void onClick(View view) { openChannel(); }
            @Override public void updateDrawState(TextPaint paint) {
                super.updateDrawState(paint);
                paint.setColor(COLOR_AMBAR);
                paint.setUnderlineText(true);
            }
        }, inviteStart, inviteEnd, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        TextView body = text("", 15, COLOR_OFFWHITE, false);
        body.setText(about);
        body.setLineSpacing(0, 1.25f);
        body.setPadding(dp(20), dp(18), dp(20), dp(10));
        body.setMovementMethod(LinkMovementMethod.getInstance());
        body.setHighlightColor(Color.TRANSPARENT);
        body.setContentDescription(ABOUT_TEXT);
        ScrollView scroll = new ScrollView(this);
        scroll.addView(body);
        new AlertDialog.Builder(this)
            .setView(scroll)
            .setPositiveButton("Fechar", null)
            .show();
    }

    /** Convite discreto: só abre o navegador se a pessoa clicar. */
    private TextView channelInvite() {
        TextView invite = text("☕ Conheça o canal Seu Bit", 14,
                               COLOR_AMBAR, false);
        invite.setGravity(Gravity.CENTER);
        invite.setPadding(dp(12), dp(22), dp(12), dp(10));
        invite.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View v) { openChannel(); }
        });
        return invite;
    }

    private void showScreen(LinearLayout content, String name) {
        screen = name;
        delayButton = null;
        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(COLOR_GRAFITE);
        scroll.addView(content);
        setContentView(scroll);
    }

    private TextView statusLine(LinearLayout parent) {
        statusView = text("", 15, COLOR_AMBAR, false);
        statusView.setPadding(0, dp(12), 0, 0);
        parent.addView(statusView);
        return statusView;
    }

    private void setStatus(String message, boolean warning) {
        if (statusView != null) {
            statusView.setTextColor(warning ? COLOR_AMBAR : COLOR_VERDE);
            statusView.setText(message == null ? "" : message);
        }
    }

    private void toast(String message) {
        Toast.makeText(this, message, Toast.LENGTH_LONG).show();
    }

    // ------------------------------------------------------------------
    // Trabalho pesado fora da tela (Argon2id leva segundos)
    // ------------------------------------------------------------------

    private interface Task<T> { T run() throws Exception; }
    private interface Done<T> { void on(T value); }
    private interface Fail { void on(Exception error); }

    private <T> void runAsync(String message, final Task<T> task,
                              final Done<T> done, final Fail fail) {
        LinearLayout box = column(20);
        ProgressBar progress = new ProgressBar(this);
        box.addView(progress);
        TextView label = text(message, 16, COLOR_OFFWHITE, false);
        label.setPadding(0, dp(14), 0, 0);
        box.addView(label);
        final AlertDialog dialog = new AlertDialog.Builder(this)
            .setView(box).setCancelable(false).create();
        dialog.show();
        executor.execute(new Runnable() {
            @Override public void run() {
                try {
                    final T value = task.run();
                    handler.post(new Runnable() {
                        @Override public void run() {
                            dialog.dismiss();
                            done.on(value);
                        }
                    });
                } catch (final Exception e) {
                    handler.post(new Runnable() {
                        @Override public void run() {
                            dialog.dismiss();
                            fail.on(e);
                        }
                    });
                }
            }
        });
    }

    // ------------------------------------------------------------------
    // Primeira abertura: criar as três perguntas/respostas
    // ------------------------------------------------------------------

    private void showCreate() {
        LinearLayout root = column(18);
        root.addView(header("Crie o seu cofre neste aparelho"));
        root.addView(text(
            "O cofre abre com as respostas de três perguntas suas. "
            + "As perguntas ficam visíveis na tela de desbloqueio; as "
            + "respostas nunca são guardadas e não há recuperação se "
            + "você esquecer uma delas. Escolha respostas fortes e nada "
            + "óbvias — e faça o backup cifrado logo depois de criar.",
            15, COLOR_OFFWHITE, false));

        final EditText[] questions = new EditText[3];
        final SecretField[] answers = new SecretField[3];
        final SecretField[] repeats = new SecretField[3];
        final TextView[] feedback = new TextView[3];
        String[] hints = {
            "Ex.: Qual o nome da rua onde cresci?",
            "Ex.: Qual o apelido do meu primeiro carro?",
            "Ex.: Qual a comida da minha avó que eu mais gostava?"};
        for (int i = 0; i < 3; i++) {
            final int index = i;
            LinearLayout card = card();
            card.addView(text("Pergunta " + (i + 1), 16, COLOR_VERDE, true));
            questions[i] = input(hints[i], TYPE_TEXT);
            card.addView(questions[i]);
            card.addView(label("Resposta (fica escondida):"));
            answers[i] = secretField("Resposta " + (i + 1), false);
            card.addView(answers[i].view);
            card.addView(label("Repita a resposta:"));
            repeats[i] = secretField("Repita a resposta " + (i + 1), false);
            card.addView(repeats[i].view);
            feedback[i] = text("", 14, COLOR_MUTED, false);
            feedback[i].setPadding(0, dp(8), 0, 0);
            card.addView(feedback[i]);
            root.addView(card);
            TextWatcher watcher = new TextWatcher() {
                @Override public void beforeTextChanged(
                        CharSequence s, int a, int b, int c) {}
                @Override public void onTextChanged(
                        CharSequence s, int a, int b, int c) {}
                @Override public void afterTextChanged(Editable s) {
                    String first = VaultCore.normalizeAnswer(
                        answers[index].edit.getText().toString());
                    String second = VaultCore.normalizeAnswer(
                        repeats[index].edit.getText().toString());
                    if (first.isEmpty() && second.isEmpty()) {
                        feedback[index].setText("");
                    } else if (first.equals(second)) {
                        feedback[index].setTextColor(COLOR_VERDE);
                        feedback[index].setText(
                            "✓ As duas digitações conferem ("
                            + first.length() + " caracteres).");
                    } else {
                        feedback[index].setTextColor(COLOR_AMBAR);
                        feedback[index].setText(
                            "As duas digitações ainda não conferem.");
                    }
                }
            };
            answers[i].edit.addTextChangedListener(watcher);
            repeats[i].edit.addTextChangedListener(watcher);
        }

        root.addView(text(
            "Antes de continuar, confirme: as perguntas ficam visíveis "
            + "no desbloqueio, não há recuperação se eu esquecer uma "
            + "resposta, e as respostas precisam ser fortes e nada óbvias.",
            15, COLOR_AMBAR, false));
        final CheckBox understood = new CheckBox(this);
        understood.setText("Entendi os avisos acima.");
        understood.setTextColor(COLOR_OFFWHITE);
        understood.setTextSize(16);
        root.addView(understood);
        statusLine(root);

        root.addView(button("Criar o cofre", true,
            new View.OnClickListener() {
                @Override public void onClick(View v) {
                    final String[] q = new String[3];
                    final String[] a = new String[3];
                    for (int i = 0; i < 3; i++) {
                        q[i] = questions[i].getText().toString();
                        a[i] = answers[i].edit.getText().toString();
                        String repeat =
                            repeats[i].edit.getText().toString();
                        if (q[i].trim().isEmpty()) {
                            setStatus("Preencha as três perguntas.", true);
                            return;
                        }
                        if (VaultCore.normalizeAnswer(a[i]).isEmpty()) {
                            setStatus("Resposta vazia não vale: responda "
                                      + "às três perguntas.", true);
                            return;
                        }
                        if (!VaultCore.normalizeAnswer(a[i]).equals(
                                VaultCore.normalizeAnswer(repeat))) {
                            setStatus("A repetição da resposta " + (i + 1)
                                      + " não confere.", true);
                            return;
                        }
                    }
                    if (!understood.isChecked()) {
                        setStatus("Confirme que entendeu os avisos.", true);
                        return;
                    }
                    runAsync("Criando o cofre… (a proteção Argon2id leva "
                             + "alguns segundos)",
                        new Task<VaultCore.Vault>() {
                            @Override public VaultCore.Vault run()
                                    throws Exception {
                                return VaultCore.create(vaultFile(), q, a);
                            }
                        },
                        new Done<VaultCore.Vault>() {
                            @Override public void on(VaultCore.Vault created) {
                                vault = created;
                                registerSuccess();
                                lastActivityElapsed =
                                    SystemClock.elapsedRealtime();
                                showList();
                                toast("Cofre criado. Faça já o backup "
                                      + "cifrado em “Exportar backup”.");
                            }
                        },
                        new Fail() {
                            @Override public void on(Exception e) {
                                setStatus(e.getMessage(), true);
                            }
                        });
                }
            }));
        root.addView(button("Já tenho um backup — restaurar", false,
            new View.OnClickListener() {
                @Override public void onClick(View v) { pickRestoreFile(); }
            }));
        root.addView(channelInvite());
        showScreen(root, "criar");
    }

    // ------------------------------------------------------------------
    // Desbloqueio
    // ------------------------------------------------------------------

    private void showUnlock() {
        LinearLayout root = column(18);
        root.addView(header("Cofre bloqueado"));
        List<String> questions;
        try {
            questions = VaultCore.readQuestions(
                java.nio.file.Files.readAllBytes(vaultFile().toPath()));
        } catch (Exception e) {
            root.addView(text(VaultCore.GENERIC_OPEN_ERROR, 16,
                              COLOR_AMBAR, false));
            root.addView(text(
                "Se o arquivo do cofre estiver danificado, restaure o "
                + "backup cifrado mais recente.", 15, COLOR_OFFWHITE, false));
            statusLine(root);
            root.addView(button("Restaurar backup", true,
                new View.OnClickListener() {
                    @Override public void onClick(View v) {
                        pickRestoreFile();
                    }
                }));
            root.addView(channelInvite());
            showScreen(root, "desbloquear");
            return;
        }
        root.addView(text(
            "Responda às suas três perguntas. Maiúsculas, acentos e "
            + "espaços extras não importam; as palavras importam.",
            15, COLOR_OFFWHITE, false));
        final SecretField[] answers = new SecretField[3];
        for (int i = 0; i < 3; i++) {
            LinearLayout card = card();
            card.addView(text(questions.get(i), 16, COLOR_OFFWHITE, true));
            answers[i] = secretField("Resposta " + (i + 1), false);
            card.addView(answers[i].view);
            root.addView(card);
        }
        statusLine(root);
        Button open = button("Abrir o cofre", true,
            new View.OnClickListener() {
                @Override public void onClick(View v) {
                    if (delayBlocks()) return;
                    final String[] a = new String[3];
                    for (int i = 0; i < 3; i++) {
                        a[i] = answers[i].edit.getText().toString();
                    }
                    runAsync("Abrindo o cofre… (a proteção Argon2id leva "
                             + "alguns segundos)",
                        new Task<VaultCore.Vault>() {
                            @Override public VaultCore.Vault run()
                                    throws Exception {
                                return VaultCore.open(vaultFile(), a);
                            }
                        },
                        new Done<VaultCore.Vault>() {
                            @Override public void on(VaultCore.Vault opened) {
                                vault = opened;
                                registerSuccess();
                                lastActivityElapsed =
                                    SystemClock.elapsedRealtime();
                                showList();
                            }
                        },
                        new Fail() {
                            @Override public void on(Exception e) {
                                if (e instanceof VaultCore.OpenException) {
                                    registerFailure();
                                    setStatus(VaultCore.GENERIC_OPEN_ERROR,
                                              true);
                                } else {
                                    setStatus("Não foi possível ler o cofre "
                                              + "neste aparelho.", true);
                                }
                            }
                        });
                }
            });
        open.setTag("Abrir o cofre");
        root.addView(open);
        root.addView(button("Restaurar backup", false,
            new View.OnClickListener() {
                @Override public void onClick(View v) { pickRestoreFile(); }
            }));
        root.addView(channelInvite());
        showScreen(root, "desbloquear");
        delayButton = open;
        updateDelayButton();
    }

    // ------------------------------------------------------------------
    // Lista / busca
    // ------------------------------------------------------------------

    private void showList() {
        if (vault == null || vault.isLocked()) {
            lockVault(null);
            return;
        }
        LinearLayout root = column(18);
        root.addView(header("Cofre aberto"));
        final EditText search = input("Buscar por título, usuário ou site…",
                                      TYPE_TEXT);
        root.addView(search);
        final LinearLayout entriesBox = new LinearLayout(this);
        entriesBox.setOrientation(LinearLayout.VERTICAL);
        root.addView(entriesBox);
        statusLine(root);
        final Runnable rebuild = new Runnable() {
            @Override public void run() {
                entriesBox.removeAllViews();
                List<VaultCore.Entry> found =
                    vault.search(search.getText().toString());
                if (found.isEmpty()) {
                    TextView empty = text(
                        vault.entries().isEmpty()
                            ? "Nenhuma entrada ainda. Toque em “Nova "
                              + "entrada” para guardar a primeira."
                            : "Nada encontrado para essa busca.",
                        15, COLOR_MUTED, false);
                    empty.setPadding(0, dp(16), 0, 0);
                    entriesBox.addView(empty);
                    return;
                }
                for (final VaultCore.Entry entry : found) {
                    LinearLayout card = card();
                    card.addView(text(entry.titulo(), 18,
                                      COLOR_OFFWHITE, true));
                    String subtitle = entry.usuario();
                    if (!entry.url().isEmpty()) {
                        subtitle = subtitle.isEmpty()
                            ? entry.url()
                            : subtitle + "  •  " + entry.url();
                    }
                    if (!subtitle.isEmpty()) {
                        card.addView(text(subtitle, 14, COLOR_MUTED, false));
                    }
                    card.setOnClickListener(new View.OnClickListener() {
                        @Override public void onClick(View v) {
                            showEdit(entry.id());
                        }
                    });
                    entriesBox.addView(card);
                }
            }
        };
        search.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(
                    CharSequence s, int a, int b, int c) {}
            @Override public void onTextChanged(
                    CharSequence s, int a, int b, int c) {}
            @Override public void afterTextChanged(Editable s) {
                rebuild.run();
            }
        });
        rebuild.run();

        root.addView(button("Nova entrada", true,
            new View.OnClickListener() {
                @Override public void onClick(View v) { showEdit(null); }
            }));
        root.addView(button("Exportar backup cifrado", false,
            new View.OnClickListener() {
                @Override public void onClick(View v) { exportDialog(); }
            }));
        root.addView(button("Restaurar backup", false,
            new View.OnClickListener() {
                @Override public void onClick(View v) { pickRestoreFile(); }
            }));
        root.addView(button("Trocar as três perguntas", false,
            new View.OnClickListener() {
                @Override public void onClick(View v) {
                    showChangeQuestions();
                }
            }));
        root.addView(button("Bloquear agora", false,
            new View.OnClickListener() {
                @Override public void onClick(View v) {
                    lockVault("Cofre bloqueado.");
                }
            }));
        root.addView(channelInvite());
        showScreen(root, "lista");
    }

    // ------------------------------------------------------------------
    // Entrada: ver / criar / editar / excluir
    // ------------------------------------------------------------------

    private void showEdit(final String entryId) {
        final VaultCore.Entry existing =
            entryId == null ? null : vault.find(entryId);
        LinearLayout root = column(18);
        root.addView(header(existing == null ? "Nova entrada"
                                             : "Entrada do cofre"));
        LinearLayout card = card();
        card.addView(label("Título *"));
        final EditText titulo = input("Ex.: Banco, e-mail, cartão…",
                                      TYPE_TEXT);
        card.addView(titulo);
        card.addView(label("Usuário"));
        final EditText usuario = input("Usuário ou e-mail de acesso",
            InputType.TYPE_CLASS_TEXT
            | InputType.TYPE_TEXT_VARIATION_EMAIL_ADDRESS
            | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        card.addView(usuario);
        card.addView(label("Senha"));
        final SecretField senha = secretField("Senha", true);
        card.addView(senha.view);
        card.addView(copyRow(senha));
        card.addView(label("PIN"));
        final SecretField pin = secretField("PIN", true);
        card.addView(pin.view);
        card.addView(copyRow(pin));
        card.addView(label("Site (URL)"));
        final EditText url = input("Ex.: https://…",
            InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI
            | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        card.addView(url);
        card.addView(label("Notas"));
        final EditText notas = input("Anotações (ficam cifradas no cofre)",
            TYPE_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        notas.setMinLines(3);
        notas.setGravity(Gravity.TOP);
        card.addView(notas);
        root.addView(card);
        if (existing != null) {
            titulo.setText(existing.titulo());
            usuario.setText(existing.usuario());
            senha.edit.setText(existing.senha());
            pin.edit.setText(existing.pin());
            url.setText(existing.url());
            notas.setText(existing.notas());
        }
        statusLine(root);
        root.addView(button("Salvar", true, new View.OnClickListener() {
            @Override public void onClick(View v) {
                final String t = titulo.getText().toString();
                if (t.trim().isEmpty()) {
                    setStatus("A entrada precisa de um título.", true);
                    return;
                }
                final String u = usuario.getText().toString();
                final String s = senha.edit.getText().toString();
                final String p = pin.edit.getText().toString();
                final String site = url.getText().toString();
                final String n = notas.getText().toString();
                runAsync("Salvando…",
                    new Task<Boolean>() {
                        @Override public Boolean run() throws Exception {
                            if (existing == null) {
                                vault.add(t, u, s, p, site, n);
                            } else {
                                vault.update(existing.id(), t, u, s, p,
                                             site, n);
                            }
                            vault.save();
                            return Boolean.TRUE;
                        }
                    },
                    new Done<Boolean>() {
                        @Override public void on(Boolean ok) {
                            showList();
                            toast("Entrada salva no cofre cifrado.");
                        }
                    },
                    new Fail() {
                        @Override public void on(Exception e) {
                            setStatus("Não foi possível salvar: "
                                      + e.getMessage(), true);
                        }
                    });
            }
        }));
        if (existing != null) {
            root.addView(button("Excluir esta entrada", false,
                new View.OnClickListener() {
                    @Override public void onClick(View v) {
                        new AlertDialog.Builder(MainActivity.this)
                            .setTitle("Excluir entrada?")
                            .setMessage("“" + existing.titulo()
                                + "” será apagada do cofre. Não há "
                                + "desfazer — o backup antigo, se existir, "
                                + "continua com ela.")
                            .setNegativeButton("Cancelar", null)
                            .setPositiveButton("Excluir",
                                new DialogInterface.OnClickListener() {
                                    @Override public void onClick(
                                            DialogInterface d, int which) {
                                        runAsync("Excluindo…",
                                            new Task<Boolean>() {
                                                @Override
                                                public Boolean run()
                                                        throws Exception {
                                                    vault.delete(
                                                        existing.id());
                                                    vault.save();
                                                    return Boolean.TRUE;
                                                }
                                            },
                                            new Done<Boolean>() {
                                                @Override
                                                public void on(Boolean ok) {
                                                    showList();
                                                    toast("Entrada excluída.");
                                                }
                                            },
                                            new Fail() {
                                                @Override
                                                public void on(
                                                        Exception e) {
                                                    setStatus(
                                                        "Não foi possível "
                                                        + "excluir: "
                                                        + e.getMessage(),
                                                        true);
                                                }
                                            });
                                    }
                                })
                            .show();
                    }
                }));
        }
        root.addView(button("Voltar", false, new View.OnClickListener() {
            @Override public void onClick(View v) { showList(); }
        }));
        root.addView(channelInvite());
        showScreen(root, "editar");
    }

    private LinearLayout copyRow(final SecretField field) {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.END);
        Button copy = smallButton("Copiar", new View.OnClickListener() {
            @Override public void onClick(View v) {
                copySecret(field.edit.getText().toString());
            }
        });
        row.addView(copy);
        return row;
    }

    private void copySecret(String value) {
        if (value == null || value.isEmpty()) {
            toast("Nada para copiar: o campo está vazio.");
            return;
        }
        ClipboardManager clipboard = (ClipboardManager)
            getSystemService(Context.CLIPBOARD_SERVICE);
        ClipData clip = ClipData.newPlainText("bitcofre", value);
        if (Build.VERSION.SDK_INT >= 33) {
            PersistableBundle extras = new PersistableBundle();
            extras.putBoolean("android.content.extra.IS_SENSITIVE", true);
            clip.getDescription().setExtras(extras);
        }
        clipboard.setPrimaryClip(clip);
        handler.removeCallbacks(clearClipboardRunnable);
        handler.postDelayed(clearClipboardRunnable, CLIPBOARD_CLEAR_MS);
        toast("Copiado. A área de transferência será limpa em 20s.");
    }

    private final Runnable clearClipboardRunnable = new Runnable() {
        @Override public void run() { clearClipboardIfOurs(); }
    };

    private void clearClipboardIfOurs() {
        try {
            ClipboardManager clipboard = (ClipboardManager)
                getSystemService(Context.CLIPBOARD_SERVICE);
            if (clipboard != null && clipboard.hasPrimaryClip()
                    && clipboard.getPrimaryClipDescription() != null
                    && "bitcofre".equals(
                        clipboard.getPrimaryClipDescription().getLabel()
                            == null ? null
                            : clipboard.getPrimaryClipDescription()
                                .getLabel().toString())) {
                if (Build.VERSION.SDK_INT >= 28) {
                    clipboard.clearPrimaryClip();
                } else {
                    clipboard.setPrimaryClip(
                        ClipData.newPlainText("", ""));
                }
            }
        } catch (Exception ignored) {
            // Melhor esforço: alguns aparelhos limitam o acesso.
        }
    }

    // ------------------------------------------------------------------
    // Trocar as três perguntas/respostas
    // ------------------------------------------------------------------

    private void showChangeQuestions() {
        LinearLayout root = column(18);
        root.addView(header("Trocar as três perguntas"));
        root.addView(text(
            "As entradas continuam as mesmas; só as perguntas e "
            + "respostas mudam. Atenção: backups antigos continuam "
            + "abrindo com as respostas antigas — depois de trocar, "
            + "exporte um backup novo e substitua o antigo.",
            15, COLOR_OFFWHITE, false));
        final EditText[] questions = new EditText[3];
        final SecretField[] answers = new SecretField[3];
        final SecretField[] repeats = new SecretField[3];
        List<String> current = vault.questions();
        for (int i = 0; i < 3; i++) {
            LinearLayout card = card();
            card.addView(text("Nova pergunta " + (i + 1), 16,
                              COLOR_VERDE, true));
            questions[i] = input("Pergunta " + (i + 1), TYPE_TEXT);
            if (i < current.size()) questions[i].setText(current.get(i));
            card.addView(questions[i]);
            card.addView(label("Nova resposta (fica escondida):"));
            answers[i] = secretField("Nova resposta " + (i + 1), false);
            card.addView(answers[i].view);
            card.addView(label("Repita a nova resposta:"));
            repeats[i] = secretField("Repita a resposta " + (i + 1), false);
            card.addView(repeats[i].view);
            root.addView(card);
        }
        statusLine(root);
        root.addView(button("Trocar perguntas e respostas", true,
            new View.OnClickListener() {
                @Override public void onClick(View v) {
                    final String[] q = new String[3];
                    final String[] a = new String[3];
                    for (int i = 0; i < 3; i++) {
                        q[i] = questions[i].getText().toString();
                        a[i] = answers[i].edit.getText().toString();
                        if (q[i].trim().isEmpty()
                                || VaultCore.normalizeAnswer(a[i]).isEmpty()) {
                            setStatus("Preencha as três perguntas e "
                                      + "respostas.", true);
                            return;
                        }
                        if (!VaultCore.normalizeAnswer(a[i]).equals(
                                VaultCore.normalizeAnswer(
                                    repeats[i].edit.getText().toString()))) {
                            setStatus("A repetição da resposta " + (i + 1)
                                      + " não confere.", true);
                            return;
                        }
                    }
                    runAsync("Trocando as perguntas… (Argon2id leva "
                             + "alguns segundos)",
                        new Task<Boolean>() {
                            @Override public Boolean run() throws Exception {
                                vault.changeQuestions(q, a);
                                return Boolean.TRUE;
                            }
                        },
                        new Done<Boolean>() {
                            @Override public void on(Boolean ok) {
                                showList();
                                toast("Perguntas trocadas. Exporte um "
                                      + "backup novo e substitua o antigo.");
                            }
                        },
                        new Fail() {
                            @Override public void on(Exception e) {
                                setStatus("Não foi possível trocar: "
                                          + e.getMessage(), true);
                            }
                        });
                }
            }));
        root.addView(button("Voltar", false, new View.OnClickListener() {
            @Override public void onClick(View v) { showList(); }
        }));
        root.addView(channelInvite());
        showScreen(root, "trocar");
    }

    // ------------------------------------------------------------------
    // Backup único cifrado: exportar / compartilhar / restaurar
    // ------------------------------------------------------------------

    /**
     * Tela própria de exportação (não usar AlertDialog com
     * setMessage + setItems: o Android mostra a mensagem e esconde
     * a lista, sobrando só o botão Cancelar — defeito relatado em
     * aparelho real na versão 2026-12-21e). Aqui as duas rotas são
     * botões grandes, sempre visíveis.
     */
    private void exportDialog() {
        LinearLayout root = column(18);
        root.addView(header("Exportar backup cifrado"));
        LinearLayout card = card();
        card.addView(text(
            "Um único arquivo cifrado: " + VaultCore.BACKUP_FILENAME
            + ". Guarde no Google Drive ou numa pasta sua, sempre "
            + "substituindo o backup anterior — só o mais recente "
            + "vale. Quem tiver o arquivo ainda precisa das suas "
            + "três respostas para abrir.",
            15, COLOR_OFFWHITE, false));
        root.addView(card);
        root.addView(button(
            "Salvar em pasta ou no Google Drive",
            true, new View.OnClickListener() {
                @Override public void onClick(View v) {
                    prepareExport(true);
                }
            }));
        root.addView(text(
            "Abre o seletor de arquivos do Android: escolha "
            + "Downloads, uma pasta sua ou o Google Drive e "
            + "confirme o nome " + VaultCore.BACKUP_FILENAME + ".",
            14, COLOR_MUTED, false));
        root.addView(button(
            "Compartilhar (Drive, e-mail, outro app)",
            false, new View.OnClickListener() {
                @Override public void onClick(View v) {
                    prepareExport(false);
                }
            }));
        root.addView(text(
            "Se uma das rotas não abrir no seu aparelho, volte "
            + "a esta tela e use a outra.",
            14, COLOR_MUTED, false));
        statusLine(root);
        root.addView(button("Voltar", false,
            new View.OnClickListener() {
                @Override public void onClick(View v) { showList(); }
            }));
        root.addView(channelInvite());
        showScreen(root, "exportar");
    }

    private void prepareExport(final boolean viaPicker) {
        runAsync("Preparando o backup cifrado…",
            new Task<byte[]>() {
                @Override public byte[] run() throws Exception {
                    return vault.exportBackupBytes();
                }
            },
            new Done<byte[]>() {
                @Override public void on(byte[] bytes) {
                    pendingExportBytes = bytes;
                    if (viaPicker) {
                        Intent intent = new Intent(
                            Intent.ACTION_CREATE_DOCUMENT);
                        intent.addCategory(Intent.CATEGORY_OPENABLE);
                        intent.setType("application/octet-stream");
                        intent.putExtra(Intent.EXTRA_TITLE,
                                        VaultCore.BACKUP_FILENAME);
                        externalFlow = true;
                        try {
                            startActivityForResult(intent, REQ_EXPORT);
                        } catch (ActivityNotFoundException e) {
                            externalFlow = false;
                            exportDialog();
                            setStatus("O seletor de arquivos não "
                                + "abriu neste aparelho. Use o botão "
                                + "Compartilhar abaixo.", true);
                        }
                    } else {
                        shareBackup(bytes);
                    }
                }
            },
            new Fail() {
                @Override public void on(Exception e) {
                    setStatus("Não foi possível preparar o backup: "
                              + e.getMessage(), true);
                }
            });
    }

    private void shareBackup(final byte[] bytes) {
        runAsync("Preparando o compartilhamento…",
            new Task<Boolean>() {
                @Override public Boolean run() throws Exception {
                    File file = BackupProvider.backupFile(
                        MainActivity.this);
                    file.getParentFile().mkdirs();
                    FileOutputStream out = new FileOutputStream(file);
                    try {
                        out.write(bytes);
                        out.flush();
                        out.getFD().sync();
                    } finally {
                        out.close();
                    }
                    return Boolean.TRUE;
                }
            },
            new Done<Boolean>() {
                @Override public void on(Boolean ok) {
                    Intent send = new Intent(Intent.ACTION_SEND);
                    send.setType("application/octet-stream");
                    send.putExtra(Intent.EXTRA_STREAM,
                                  BackupProvider.backupUri());
                    send.putExtra(Intent.EXTRA_SUBJECT,
                                  VaultCore.BACKUP_FILENAME);
                    send.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                    send.setClipData(ClipData.newUri(
                        getContentResolver(), VaultCore.BACKUP_FILENAME,
                        BackupProvider.backupUri()));
                    externalFlow = true;
                    try {
                        startActivity(Intent.createChooser(
                            send, "Compartilhar backup cifrado"));
                    } catch (ActivityNotFoundException e) {
                        externalFlow = false;
                        exportDialog();
                        setStatus("Nenhum app de compartilhamento "
                            + "abriu. Use o botão Salvar em pasta "
                            + "acima.", true);
                    }
                }
            },
            new Fail() {
                @Override public void on(Exception e) {
                    setStatus("Não foi possível preparar o backup: "
                              + e.getMessage(), true);
                }
            });
    }

    private void pickRestoreFile() {
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("*/*");
        intent.putExtra(Intent.EXTRA_MIME_TYPES, new String[] {
            "application/json", "application/octet-stream", "text/plain"});
        externalFlow = true;
        try {
            startActivityForResult(intent, REQ_RESTORE);
        } catch (ActivityNotFoundException e) {
            externalFlow = false;
            toast("Nenhum app de arquivos encontrado para escolher "
                  + "o backup.");
        }
    }

    private void cancelRestore() {
        pendingRestoreBytes = null;
        if (vault != null && !vault.isLocked()) {
            showList();
        } else if (vaultFile().exists()) {
            showUnlock();
        } else {
            showCreate();
        }
    }

    private void showRestorePrompt(final byte[] backupBytes) {
        List<String> questions;
        try {
            questions = VaultCore.readQuestions(backupBytes);
        } catch (VaultCore.OpenException e) {
            toast(VaultCore.GENERIC_RESTORE_ERROR);
            cancelRestore();
            return;
        }
        pendingRestoreBytes = backupBytes;
        LinearLayout root = column(18);
        root.addView(header("Restaurar backup"));
        root.addView(text(
            "Responda somente às três perguntas do backup. A restauração "
            + "só acontece se as três respostas conferirem; se algo "
            + "estiver errado, o cofre atual não é alterado."
            + (vaultFile().exists()
                ? " Ao restaurar, o cofre deste aparelho é substituído "
                  + "pelo conteúdo do backup."
                : ""),
            15, COLOR_OFFWHITE, false));
        final SecretField[] answers = new SecretField[3];
        for (int i = 0; i < 3; i++) {
            LinearLayout card = card();
            card.addView(text(questions.get(i), 16, COLOR_OFFWHITE, true));
            answers[i] = secretField("Resposta " + (i + 1), false);
            card.addView(answers[i].view);
            root.addView(card);
        }
        statusLine(root);
        Button restore = button("Restaurar este backup", true,
            new View.OnClickListener() {
                @Override public void onClick(View v) {
                    if (delayBlocks()) return;
                    final String[] a = new String[3];
                    for (int i = 0; i < 3; i++) {
                        a[i] = answers[i].edit.getText().toString();
                    }
                    runAsync("Conferindo as três respostas… (Argon2id "
                             + "leva alguns segundos)",
                        new Task<VaultCore.Vault>() {
                            @Override public VaultCore.Vault run()
                                    throws Exception {
                                return VaultCore.restoreBackup(
                                    backupBytes, vaultFile(), a);
                            }
                        },
                        new Done<VaultCore.Vault>() {
                            @Override public void on(VaultCore.Vault restored) {
                                if (vault != null) vault.lock();
                                vault = restored;
                                pendingRestoreBytes = null;
                                registerSuccess();
                                lastActivityElapsed =
                                    SystemClock.elapsedRealtime();
                                showList();
                                toast("Backup restaurado e cofre aberto.");
                            }
                        },
                        new Fail() {
                            @Override public void on(Exception e) {
                                if (e instanceof VaultCore.OpenException) {
                                    registerFailure();
                                    setStatus(
                                        VaultCore.GENERIC_RESTORE_ERROR,
                                        true);
                                } else {
                                    setStatus("Não foi possível gravar o "
                                              + "cofre restaurado neste "
                                              + "aparelho. O cofre atual "
                                              + "não foi alterado.", true);
                                }
                            }
                        });
                }
            });
        restore.setTag("Restaurar este backup");
        root.addView(restore);
        root.addView(button("Cancelar", false,
            new View.OnClickListener() {
                @Override public void onClick(View v) { cancelRestore(); }
            }));
        root.addView(channelInvite());
        showScreen(root, "restaurar");
        delayButton = restore;
        updateDelayButton();
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode,
                                    Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        externalFlow = false;
        lastActivityElapsed = SystemClock.elapsedRealtime();
        if (resultCode != RESULT_OK || data == null
                || data.getData() == null) {
            if (requestCode == REQ_EXPORT) pendingExportBytes = null;
            return;
        }
        final Uri uri = data.getData();
        if (requestCode == REQ_EXPORT && pendingExportBytes != null) {
            final byte[] bytes = pendingExportBytes;
            pendingExportBytes = null;
            runAsync("Salvando o backup cifrado…",
                new Task<Boolean>() {
                    @Override public Boolean run() throws Exception {
                        OutputStream out =
                            getContentResolver().openOutputStream(uri, "wt");
                        if (out == null) {
                            throw new IOException("destino indisponível");
                        }
                        try {
                            out.write(bytes);
                            out.flush();
                        } finally {
                            out.close();
                        }
                        return Boolean.TRUE;
                    }
                },
                new Done<Boolean>() {
                    @Override public void on(Boolean ok) {
                        toast("Backup cifrado salvo. Se já existia um "
                              + "backup antigo no destino, apague-o: só "
                              + "o mais recente vale.");
                    }
                },
                new Fail() {
                    @Override public void on(Exception e) {
                        toast("Não foi possível salvar o backup no "
                              + "destino escolhido.");
                    }
                });
        } else if (requestCode == REQ_RESTORE) {
            runAsync("Lendo o arquivo escolhido…",
                new Task<byte[]>() {
                    @Override public byte[] run() throws Exception {
                        InputStream in =
                            getContentResolver().openInputStream(uri);
                        if (in == null) {
                            throw new IOException("arquivo indisponível");
                        }
                        try {
                            ByteArrayOutputStream buffer =
                                new ByteArrayOutputStream();
                            byte[] chunk = new byte[8192];
                            long total = 0;
                            int read;
                            while ((read = in.read(chunk)) > 0) {
                                total += read;
                                if (total > MAX_BACKUP_BYTES) {
                                    throw new IOException(
                                        "arquivo grande demais");
                                }
                                buffer.write(chunk, 0, read);
                            }
                            return buffer.toByteArray();
                        } finally {
                            in.close();
                        }
                    }
                },
                new Done<byte[]>() {
                    @Override public void on(byte[] bytes) {
                        showRestorePrompt(bytes);
                    }
                },
                new Fail() {
                    @Override public void on(Exception e) {
                        toast(VaultCore.GENERIC_RESTORE_ERROR);
                    }
                });
        }
    }
}

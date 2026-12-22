package br.seubit.bitcofre;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;

import java.io.File;
import java.io.FileNotFoundException;

/**
 * Serve, somente leitura e só com permissão temporária concedida pelo
 * compartilhamento, o arquivo cifrado de backup guardado no cache do
 * app (cacheDir/backup/bitcofre-backup.bitcofre.json). É assim que o
 * "Compartilhar backup" entrega o arquivo ao Google Drive ou a outro
 * app escolhido pelo usuário, sem permissão de armazenamento e sem
 * login automático em nuvem nenhuma. O conteúdo servido é sempre o
 * backup cifrado — nunca texto puro.
 */
public class BackupProvider extends ContentProvider {

    static final String AUTHORITY = "br.seubit.bitcofre.backup";

    static File backupFile(android.content.Context context) {
        return new File(new File(context.getCacheDir(), "backup"),
                        VaultCore.BACKUP_FILENAME);
    }

    static Uri backupUri() {
        return Uri.parse("content://" + AUTHORITY + "/"
                         + VaultCore.BACKUP_FILENAME);
    }

    @Override
    public boolean onCreate() {
        return true;
    }

    private File resolve(Uri uri) throws FileNotFoundException {
        if (!VaultCore.BACKUP_FILENAME.equals(uri.getLastPathSegment())) {
            throw new FileNotFoundException("arquivo desconhecido");
        }
        File file = backupFile(getContext());
        try {
            String canonical = file.getCanonicalPath();
            String allowed = backupFile(getContext()).getCanonicalPath();
            if (!canonical.equals(allowed) || !file.isFile()) {
                throw new FileNotFoundException("backup não encontrado");
            }
        } catch (java.io.IOException e) {
            throw new FileNotFoundException("backup não encontrado");
        }
        return file;
    }

    @Override
    public ParcelFileDescriptor openFile(Uri uri, String mode)
            throws FileNotFoundException {
        if (!"r".equals(mode)) {
            throw new FileNotFoundException("somente leitura");
        }
        return ParcelFileDescriptor.open(
            resolve(uri), ParcelFileDescriptor.MODE_READ_ONLY);
    }

    @Override
    public Cursor query(Uri uri, String[] projection, String selection,
                        String[] selectionArgs, String sortOrder) {
        MatrixCursor cursor = new MatrixCursor(
            new String[] {OpenableColumns.DISPLAY_NAME,
                          OpenableColumns.SIZE});
        try {
            File file = resolve(uri);
            cursor.addRow(new Object[] {VaultCore.BACKUP_FILENAME,
                                        file.length()});
        } catch (FileNotFoundException e) {
            // Cursor vazio: quem pediu recebe "não encontrado".
        }
        return cursor;
    }

    @Override
    public String getType(Uri uri) {
        return "application/octet-stream";
    }

    @Override
    public Uri insert(Uri uri, ContentValues values) {
        throw new UnsupportedOperationException("somente leitura");
    }

    @Override
    public int delete(Uri uri, String selection, String[] selectionArgs) {
        throw new UnsupportedOperationException("somente leitura");
    }

    @Override
    public int update(Uri uri, ContentValues values, String selection,
                      String[] selectionArgs) {
        throw new UnsupportedOperationException("somente leitura");
    }
}

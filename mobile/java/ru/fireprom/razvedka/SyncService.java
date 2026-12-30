package ru.fireprom.razvedka;

import android.app.Service;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.IBinder;
import org.jsoup.Jsoup;
import org.jsoup.nodes.Document;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class SyncService extends Service {
    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        executor.execute(() -> {
            SharedPreferences prefs = getSharedPreferences("rz_data", MODE_PRIVATE);
            try {
                // Пример запроса к сайту (замените на реальный URL конкурента)
                Document doc = Jsoup.connect("https://spb.mosdveri.ru/podezdnye_dveri/").timeout(10000).get();
                // Здесь мы могли бы спарсить цены: doc.select(".price")
                prefs.edit().putString("last_sync", String.valueOf(System.currentTimeMillis())).apply();
            } catch (Exception e) {
                e.printStackTrace();
            }
            stopSelf();
        });
        return START_NOT_STICKY;
    }
    @Override
    public IBinder onBind(Intent intent) { return null; }
}

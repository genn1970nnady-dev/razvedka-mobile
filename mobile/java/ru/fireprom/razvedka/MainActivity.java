package ru.fireprom.razvedka;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.graphics.Color;
import android.os.Bundle;
import android.util.Log;
import android.view.Gravity;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.Toast;
import org.jsoup.Jsoup;
import org.jsoup.nodes.Document;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class MainActivity extends Activity {
    private WebView web;

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        FrameLayout root = new FrameLayout(this);
        web = new WebView(this);
        root.addView(web, new FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));

        Button btnParse = new Button(this);
        btnParse.setText("⚡");
        btnParse.setTextSize(24);
        btnParse.setTextColor(Color.WHITE);
        btnParse.setBackgroundColor(Color.RED);
        
        FrameLayout.LayoutParams params = new FrameLayout.LayoutParams(150, 150);
        params.gravity = Gravity.BOTTOM | Gravity.END;
        params.setMargins(0, 0, 50, 100);
        root.addView(btnParse, params);
        setContentView(root);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setCacheMode(WebSettings.LOAD_NO_CACHE);
        
        web.setWebViewClient(new WebViewClient());
        web.loadUrl("file:///android_asset/index.html?v=" + System.currentTimeMillis());

        btnParse.setOnClickListener(v -> {
            Toast.makeText(this, "Парсим сайт...", Toast.LENGTH_SHORT).show();
            btnParse.setBackgroundColor(Color.BLUE);
            
            new Thread(() -> {
                try {
                    Document doc = Jsoup.connect("https://spb.mosdveri.ru/podezdnye_dveri/")
                            .userAgent("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
                            .timeout(15000).get();
                    
                    String pageText = doc.body().text();
                    Pattern pattern = Pattern.compile("(\\d{1,3}(?:\\s\\d{3}){1,2})\\s*(?:₽|руб|р\\.)");
                    Matcher matcher = pattern.matcher(pageText);
                    
                    if (matcher.find()) {
                        String rawPrice = matcher.group(1).replaceAll("[^0-9]", "");
                        double price = Double.parseDouble(rawPrice);
                        
                        String js = "window.RZ.applyPriceUpdate({productId: 1, sourceId: 1, price: " + price + "});";
                        runOnUiThread(() -> {
                            web.evaluateJavascript(js, result -> {
                                Log.d("RZ", "Result: " + result);
                                Toast.makeText(MainActivity.this, result, Toast.LENGTH_LONG).show();
                                btnParse.setBackgroundColor(Color.GREEN);
                            });
                        });
                    } else {
                        runOnUiThread(() -> {
                            Toast.makeText(MainActivity.this, "Цена не найдена", Toast.LENGTH_SHORT).show();
                            btnParse.setBackgroundColor(Color.RED);
                        });
                    }
                } catch (Throwable e) {
                    runOnUiThread(() -> {
                        Toast.makeText(MainActivity.this, "ОШИБКА: " + e.getMessage(), Toast.LENGTH_LONG).show();
                        btnParse.setBackgroundColor(Color.RED);
                    });
                }
            }).start();
        });
    }

    @Override
    public boolean onKeyDown(int keyCode, android.view.KeyEvent event) {
        if (keyCode == android.view.KeyEvent.KEYCODE_BACK && web != null && web.canGoBack()) {
            web.goBack();
            return true;
        }
        return super.onKeyDown(keyCode, event);
    }
}

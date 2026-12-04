package com.opsdesk;

import java.awt.BasicStroke;
import java.awt.Color;
import java.awt.Font;
import java.awt.RenderingHints;
import java.awt.image.BufferedImage;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.List;

import javax.imageio.ImageIO;

/** Draws small PNG pictures with plain Java (no libraries, no display needed). */
final class Charts {

    private Charts() {
    }

    /** A line chart of hourly values, 480 by 200 pixels, as PNG bytes. */
    static byte[] lineChart(String title, List<Double> values) {
        int w = 480, h = 200, left = 40, top = 30, bottom = 25;
        var img = new BufferedImage(w, h, BufferedImage.TYPE_INT_RGB);
        var g = img.createGraphics();
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
        g.setColor(Color.WHITE);
        g.fillRect(0, 0, w, h);
        g.setColor(Color.DARK_GRAY);
        g.setFont(new Font(Font.SANS_SERIF, Font.BOLD, 13));
        g.drawString(title, left, 18);
        double max = Math.max(1.0, values.stream().mapToDouble(Double::doubleValue).max().orElse(1.0));
        int plotH = h - top - bottom, plotW = w - left - 10;
        g.setColor(new Color(220, 220, 220));
        g.drawLine(left, top + plotH, left + plotW, top + plotH);
        g.setFont(new Font(Font.SANS_SERIF, Font.PLAIN, 10));
        g.drawString(String.format("%.1f%%", max), 4, top + 8);
        g.drawString("00:00", left, h - 8);
        g.drawString("23:00", left + plotW - 30, h - 8);
        g.setColor(new Color(200, 50, 50));
        g.setStroke(new BasicStroke(2f));
        for (int i = 1; i < values.size(); i++) {
            int x1 = left + (i - 1) * plotW / (values.size() - 1), x2 = left + i * plotW / (values.size() - 1);
            int y1 = top + plotH - (int) (values.get(i - 1) / max * plotH), y2 = top + plotH - (int) (values.get(i) / max * plotH);
            g.drawLine(x1, y1, x2, y2);
        }
        g.dispose();
        return png(img);
    }

    /** A plain screenshot-like picture with a few lines of text, as PNG bytes. */
    static byte[] screen(String... lines) {
        var img = new BufferedImage(400, 120, BufferedImage.TYPE_INT_RGB);
        var g = img.createGraphics();
        g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING, RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
        g.setColor(new Color(250, 250, 250));
        g.fillRect(0, 0, 400, 120);
        g.setColor(new Color(180, 40, 40));
        g.setFont(new Font(Font.SANS_SERIF, Font.BOLD, 14));
        for (int i = 0; i < lines.length; i++) {
            g.drawString(lines[i], 16, 32 + i * 26);
            g.setColor(Color.DARK_GRAY);
            g.setFont(new Font(Font.SANS_SERIF, Font.PLAIN, 12));
        }
        g.dispose();
        return png(img);
    }

    private static byte[] png(BufferedImage img) {
        try {
            var out = new ByteArrayOutputStream();
            ImageIO.write(img, "png", out);
            return out.toByteArray();
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }
}

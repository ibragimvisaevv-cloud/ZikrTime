import javax.imageio.ImageIO;
import java.awt.image.BufferedImage;
import java.io.IOException;
import java.nio.file.*;
import java.util.*;

class JpegAudit {
    public static void main(String[] args) throws Exception {
        ImageIO.setUseCache(false);
        var sizes=new TreeMap<String,Integer>();
        List<Path> images;
        try (var stream=Files.walk(Path.of("archive/screens"))) {
            images=stream.filter(p->p.toString().endsWith(".jpg")).sorted().toList();
        }
        if(images.size()!=2424) throw new IOException("Incomplete archive");
        for(var f:images) {
            BufferedImage img=ImageIO.read(f.toFile());
            if(img==null || img.getWidth()<240 || img.getHeight()<400) throw new IOException("Cannot decode "+f);
            sizes.merge(img.getWidth()+"x"+img.getHeight(),1,Integer::sum);
            img.flush();
        }
        System.out.println("Decoded all "+images.size()+" Android originals "+sizes);
    }
}
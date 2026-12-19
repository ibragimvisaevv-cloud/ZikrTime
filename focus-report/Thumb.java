import java.awt.*;
import java.awt.image.BufferedImage;
import java.io.File;
import javax.imageio.ImageIO;
/** Smaller previews for remote validation. The originals in the archive are unchanged. */
public class Thumb {
    public static void main(String[] args) throws Exception {
        BufferedImage source=ImageIO.read(new File(args[0]));
        int width=520;
        int height=source.getHeight()*width/source.getWidth();
        BufferedImage out=new BufferedImage(width,height,BufferedImage.TYPE_INT_RGB);
        Graphics2D g=out.createGraphics();
        g.setRenderingHint(RenderingHints.KEY_INTERPOLATION,RenderingHints.VALUE_INTERPOLATION_BICUBIC);
        g.drawImage(source,0,0,width,height,null);
        g.dispose();
        ImageIO.write(out,"jpg",System.out);
    }
}

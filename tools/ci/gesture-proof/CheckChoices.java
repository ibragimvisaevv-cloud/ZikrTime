import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
/** Run only deterministic type choices on known seeds, without Android or gesture injection. */
public class CheckChoices {
    public static void main(String[] args) throws Exception {
        Path path=Path.of("supplement/events.csv");
        List<String> data=Files.readAllLines(path);
        String[] header=data.get(0).replace("\uFEFF","").split(",",-1);
        List<String> names=Arrays.asList(header);
        int group=names.indexOf("seed"), row=names.indexOf("step"), kind=names.indexOf("kind"), type=names.indexOf("api");
        Random rnd=null;
        long previous=-1;
        int seen=0,matches=0;
        List<String> out=new ArrayList<>();
        out.add("api,seed,step,recorded,generated");
        Set<Long> differentSeries=new HashSet<>();
        for(String line: data.subList(1,data.size())) {
            String[] fields=line.split(",",-1);
            long seed=Long.parseLong(fields[group]);
            if(seed!=previous) {
                rnd=new Random(seed);
                previous=seed;
            }
            // Assume a nominal window for two X and Y draws. Rare bounded-number
            // rejections can differ when a smaller dialog takes focus.
            rnd.nextInt(1080*5/6);
            rnd.nextInt(1920*7/9);
            boolean swipe=rnd.nextInt(10)<3;
            if(swipe) rnd.nextInt(1920/4);
            String anticipated=swipe?"swipe":"tap";
            seen++;
            if(fields[kind].equals(anticipated))matches++;
            else {
                differentSeries.add(seed);
                out.add(fields[type]+","+seed+","+fields[row]+","+fields[kind]+","+anticipated);
            }
        }
        Files.write(Path.of("supplement/choice-differences.csv"),out);
        String summary="Java Random at nominal 1080 x 1920. Gesture type matches = "+matches+" / "+seen+". Series needing geometry review = "+differentSeries+". This check does not compare the coordinates themselves.";
        System.out.println(summary);
        Files.writeString(Path.of("supplement/choice-count.txt"),summary+"\n");
        if(seen!=30000)throw new IllegalStateException("Missing traces");
    }
}

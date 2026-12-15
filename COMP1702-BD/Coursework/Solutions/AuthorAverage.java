// Task B.4, second version (December 2026): the average number of authors per
// paper for each year, with the aggregation moved in front of the shuffle.
//
// An average cannot be combined directly, because the average of averages is
// not the overall average. A sum and a count can. So every value in this job
// is a pair (authors, papers), pairs are added wherever they meet, and the
// division happens once, in the reducer.
//
//   map     line "authors|title|conference|year"  ->  (year, (authors, 1))
//   combine (year, [pairs])                        ->  (year, (sum, sum))
//   reduce  (year, [pairs])                        ->  (year, authors / papers)
//
// Two ways of combining are provided:
//
//   inmapper  (default) each map task keeps one pair per year in memory and
//             emits them when it finishes. Memory is bounded by the number of
//             distinct years, which is small.
//   combiner  the mapper emits one pair per paper and Hadoop runs the combiner
//             on each spill.
//
// Usage: hadoop jar AuthorAverage.jar AuthorAverage <input> <output> [inmapper|combiner]

import java.io.DataInput;
import java.io.DataOutput;
import java.io.IOException;
import java.util.HashMap;
import java.util.Map;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.DoubleWritable;
import org.apache.hadoop.io.IntWritable;
import org.apache.hadoop.io.LongWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.io.Writable;
import org.apache.hadoop.mapreduce.Job;
import org.apache.hadoop.mapreduce.Mapper;
import org.apache.hadoop.mapreduce.Reducer;
import org.apache.hadoop.mapreduce.lib.input.FileInputFormat;
import org.apache.hadoop.mapreduce.lib.output.FileOutputFormat;

public class AuthorAverage {

    /** Lines that do not have four fields, a numeric year and at least one author. */
    public enum Records { MALFORMED }

    /** The value type of the whole job: a number of authors and a number of papers. */
    public static class SumCount implements Writable {
        private long authors;
        private long papers;

        public SumCount() {
        }

        public void set(long authors, long papers) {
            this.authors = authors;
            this.papers = papers;
        }

        public long getAuthors() {
            return authors;
        }

        public long getPapers() {
            return papers;
        }

        @Override
        public void write(DataOutput out) throws IOException {
            out.writeLong(authors);
            out.writeLong(papers);
        }

        @Override
        public void readFields(DataInput in) throws IOException {
            authors = in.readLong();
            papers = in.readLong();
        }

        @Override
        public String toString() {
            return authors + "\t" + papers;
        }
    }

    /**
     * Reads one line. Returns {year, number of authors}, or null if the line is
     * not a usable record. The year is the last field and the authors are the
     * first, so a "|" inside a title does not shift either of them.
     */
    static int[] parse(String line) {
        int first = line.indexOf('|');
        int last = line.lastIndexOf('|');
        if (first <= 0 || last == first) {
            return null;
        }
        // Four fields need three separators, so there must be one in between.
        if (line.indexOf('|', first + 1) == last) {
            return null;
        }
        int year;
        try {
            year = Integer.parseInt(line.substring(last + 1).trim());
        } catch (NumberFormatException e) {
            return null;
        }
        int authors = 0;
        for (String name : line.substring(0, first).split(",")) {
            if (!name.trim().isEmpty()) {
                authors++;
            }
        }
        if (authors == 0) {
            return null;
        }
        return new int[] {year, authors};
    }

    /** One pair per paper. Used together with SumCountCombiner. */
    public static class PairMapper extends Mapper<LongWritable, Text, IntWritable, SumCount> {
        private final IntWritable year = new IntWritable();
        private final SumCount pair = new SumCount();

        @Override
        protected void map(LongWritable offset, Text line, Context context)
                throws IOException, InterruptedException {
            int[] record = parse(line.toString());
            if (record == null) {
                context.getCounter(Records.MALFORMED).increment(1);
                return;
            }
            year.set(record[0]);
            pair.set(record[1], 1);
            context.write(year, pair);
        }
    }

    /** In-mapper combining: one pair per year for the whole map task. */
    public static class InMapperCombiningMapper
            extends Mapper<LongWritable, Text, IntWritable, SumCount> {
        private final Map<Integer, long[]> totals = new HashMap<Integer, long[]>();

        @Override
        protected void map(LongWritable offset, Text line, Context context) {
            int[] record = parse(line.toString());
            if (record == null) {
                context.getCounter(Records.MALFORMED).increment(1);
                return;
            }
            long[] total = totals.get(record[0]);
            if (total == null) {
                total = new long[2];
                totals.put(record[0], total);
            }
            total[0] += record[1];
            total[1] += 1;
        }

        @Override
        protected void cleanup(Context context) throws IOException, InterruptedException {
            IntWritable year = new IntWritable();
            SumCount pair = new SumCount();
            for (Map.Entry<Integer, long[]> entry : totals.entrySet()) {
                year.set(entry.getKey());
                pair.set(entry.getValue()[0], entry.getValue()[1]);
                context.write(year, pair);
            }
        }
    }

    /** Adds pairs. Its input and output types are the same, so it is a valid combiner. */
    public static class SumCountCombiner
            extends Reducer<IntWritable, SumCount, IntWritable, SumCount> {
        private final SumCount total = new SumCount();

        @Override
        protected void reduce(IntWritable year, Iterable<SumCount> pairs, Context context)
                throws IOException, InterruptedException {
            long authors = 0;
            long papers = 0;
            for (SumCount pair : pairs) {
                authors += pair.getAuthors();
                papers += pair.getPapers();
            }
            total.set(authors, papers);
            context.write(year, total);
        }
    }

    /** Adds the pairs for a year and divides once. */
    public static class AverageReducer
            extends Reducer<IntWritable, SumCount, IntWritable, DoubleWritable> {
        private final DoubleWritable average = new DoubleWritable();

        @Override
        protected void reduce(IntWritable year, Iterable<SumCount> pairs, Context context)
                throws IOException, InterruptedException {
            long authors = 0;
            long papers = 0;
            for (SumCount pair : pairs) {
                authors += pair.getAuthors();
                papers += pair.getPapers();
            }
            average.set((double) authors / papers);
            context.write(year, average);
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 2 || args.length > 3) {
            System.err.println("Usage: AuthorAverage <input> <output> [inmapper|combiner]");
            System.exit(2);
        }
        String mode = args.length == 3 ? args[2] : "inmapper";

        Job job = Job.getInstance(new Configuration(), "author average (" + mode + ")");
        job.setJarByClass(AuthorAverage.class);

        if (mode.equals("inmapper")) {
            job.setMapperClass(InMapperCombiningMapper.class);
        } else if (mode.equals("combiner")) {
            job.setMapperClass(PairMapper.class);
            job.setCombinerClass(SumCountCombiner.class);
        } else {
            System.err.println("Unknown mode: " + mode);
            System.exit(2);
        }
        job.setReducerClass(AverageReducer.class);

        job.setMapOutputKeyClass(IntWritable.class);
        job.setMapOutputValueClass(SumCount.class);
        job.setOutputKeyClass(IntWritable.class);
        job.setOutputValueClass(DoubleWritable.class);

        FileInputFormat.addInputPath(job, new Path(args[0]));
        FileOutputFormat.setOutputPath(job, new Path(args[1]));

        System.exit(job.waitForCompletion(true) ? 0 : 1);
    }
}

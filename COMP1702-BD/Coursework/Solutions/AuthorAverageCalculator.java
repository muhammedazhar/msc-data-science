// Task B.4 as submitted in April 2024: the average number of authors per paper
// for each year. The code is copied from the coursework report and is unchanged.
//
// It gives the right averages, but it sends one record per paper to the
// reducer. AuthorAverage.java is the later version that aggregates before the
// shuffle.

import java.io.IOException;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.*;
import org.apache.hadoop.mapreduce.*;
import org.apache.hadoop.mapreduce.lib.input.FileInputFormat;
import org.apache.hadoop.mapreduce.lib.input.TextInputFormat;
import org.apache.hadoop.mapreduce.lib.output.FileOutputFormat;
import org.apache.hadoop.mapreduce.lib.output.TextOutputFormat;

public class AuthorAverageCalculator {

    public static class AuthorMapper extends Mapper<Object, Text, Text, IntWritable> {

        private Text year = new Text();
        private IntWritable authorCount = new IntWritable();

        public void map(Object key, Text value, Context context) throws IOException, InterruptedException {
            String[] fields = value.toString().split("\\|");
            if (fields.length > 3) {
                String[] authors = fields[0].split(",");
                year.set(fields[3]);
                authorCount.set(authors.length);
                context.write(year, authorCount);
            }
        }
    }

    public static class AverageReducer extends Reducer<Text, IntWritable, Text, FloatWritable> {

        private FloatWritable result = new FloatWritable();

        public void reduce(Text key, Iterable<IntWritable> values, Context context) throws IOException, InterruptedException {
            int totalAuthors = 0;
            int totalPapers = 0;
            for (IntWritable val : values) {
                totalAuthors += val.get();
                totalPapers++;
            }
            if (totalPapers > 0) {
                float avg = (float) totalAuthors / totalPapers;
                result.set(avg);
                context.write(key, result);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Configuration conf = new Configuration();
        Job job = new Job(conf, "authorAverageCalculator");
        job.setJarByClass(AuthorAverageCalculator.class);

        job.setMapperClass(AuthorMapper.class);
        // job.setCombinerClass(AverageReducer.class);
        job.setReducerClass(AverageReducer.class);

        job.setOutputKeyClass(Text.class);
        job.setOutputValueClass(IntWritable.class);
        job.setInputFormatClass(TextInputFormat.class);
        job.setOutputFormatClass(TextOutputFormat.class);

        FileInputFormat.addInputPath(job, new Path(args[0]));
        FileOutputFormat.setOutputPath(job, new Path(args[1]));

        System.exit(job.waitForCompletion(true) ? 0 : 1);
    }
}

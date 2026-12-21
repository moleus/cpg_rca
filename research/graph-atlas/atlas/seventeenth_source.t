use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(load_json digest log_lines);
use JoinedLogs qw(split_entries);
chdir "$FindBin::Bin/.." or die $!;
$ENV{GIT_NO_LAZY_FETCH}=$ENV{GIT_NO_REPLACE_OBJECTS}=1;
my $a='2020-12-01 01:10:23 INFO batch.Job - first ';
my $b='2020-12-01 01:10:23 ERROR batch.Job - second';
is_deeply(split_entries("$a$b"),[$a,$b]);
is_deeply(split_entries("text $a$b"),["text $a$b"]);
is_deeply(split_entries("$a 00:01:02 WARN next"),["$a 00:01:02 WARN next"]);
is_deeply(split_entries($a.($b=~s/01:10/24:10/r)),[$a.($b=~s/01:10/24:10/r)]);
my $records=index_by('results/joined-entries.csv','issue');
my $root='whole/results/seventeenth';
my $cases=index_by("$root/evaluation/cases.csv",'issue');
my $prior=index_by('results/typed-observations.csv','issue');
is_deeply([sort keys %$records],[sort(keys(%$prior),keys(%$cases))]);
is_deeply([sort grep {$records->{$_}{joined}} keys %$records],['CARBONDATA-2646']);
is_deeply([@{$records->{'CARBONDATA-2646'}}{qw(lines entries extra extra_errors)}],[1,8,7,4]);
for my $r (values %$records) {
    die $r->{issue} unless $r->{entries}==$r->{lines}+$r->{extra} && $r->{extra_errors}<=$r->{extra};
}
my $ed=index_by('results/seventeenth-edits.csv',qw(issue id));
my $orders=index_by('results/seventeenth-lines.csv',qw(issue id));
is(scalar keys %$ed,24);
is_deeply([sort keys %$ed],[sort keys %$orders]);
for my $key (keys %$orders) {
    my $r=$orders->{$key};
    is_deeply([@$r{qw(method prior raw_exact raw_methods deep_receiver)}],
        [@{$ed->{$key}}{qw(method prior_rank all_raw_exact all_raw_methods all_deep_receiver)}]);
    is($r->{line_only},$r->{prior}) unless $r->{promoted_only};
}
my $ctor=$orders->{'EAGLE-491/1189'};
like($ctor->{method},qr/DefaultDeduplicator\.java:58-61 DefaultDeduplicator$/);
is_deeply([@$ctor{qw(raw_exact raw_methods deep_receiver prior line_two line_only promoted_only)}],[2,-1,-1,18,4,1,1]);
is_deeply([@{$orders->{'EAGLE-491/1156'}}{qw(prior line_two line_only)}],[5,2,6]);
my $cache=$ENV{SEVENTEENTH_INPUTS};
if (!$cache) {
    done_testing;
    exit;
}
my $pairs=index_by('results/seventeenth-pairs.csv','issue');
my %desc;
for my $prefix (qw(CARBONDATA EAGLE SLIDER)) {
    for my $file (glob "$cache/jira/$prefix/*.json") {
        for my $entry (@{load_json($file)->{issues}}) {
            my $q=$entry->{key};
            next unless $cases->{$q};
            is(digest($entry->{fields}),$pairs->{$q}{fields_sha256});
            die $q if exists $desc{$q};
            $desc{$q}=$entry->{fields}{description};
        }
    }
}
is_deeply([sort keys %desc],[sort keys %$cases]);
sub git_read {
    my ($q,@cmd)=@_;
    open my $h,'-|','git','-C',"$cache/$pairs->{$q}{repo}.git",@cmd or die $!;
    local $/;
    my $s=<$h>;
    close $h or die "$q @cmd";
    return $s;
}
sub source {
    my ($q,$rev,$file)=@_;
    my $s=git_read($q,'show',"$pairs->{$q}{$rev}:$file");
    return ['',split /\r?\n/,$s];
}
my (%old,%new);
for my $q (keys %$cases) {
    my ($repo,$parent,$fix)=@{$pairs->{$q}}{qw(repo parent fix)};
    is(git_read($q,'rev-parse',"$fix^"),"$parent\n");
    my $files=git_read($q,'diff-tree','--no-commit-id','--no-renames','--diff-filter=M','-r','--name-only',$parent,$fix,'--','*.java');
    for my $file (split /\n/,$files) {
        next unless ApacheFields::production($file,'seventeenth');
        my ($base)=$file=~m{([^/]+)\.java$};
        die $q if exists $old{$base};
        $old{$base}=source($q,'parent',$file);
        $new{$base}=source($q,'fix',$file);
    }
}
is(scalar keys %old,18);
like($desc{'EAGLE-491'},qr/DefaultDeduplicator\.dedup\(DefaultDeduplicator\.java:114\)/);
like($old{DefaultDeduplicator}[36],qr/customDedupFields = new ArrayList/);
like($old{DefaultDeduplicator}[60],qr/this\.customDedupFields = customDedupFields;/);
like($old{DefaultDeduplicator}[114],qr/for \(String field : customDedupFields\)/);
like($new{DefaultDeduplicator}[60],qr/if \(customDedupFields != null\)/);
like($old{AbstractPublishPlugin}[49],qr/publishement/);
like($new{AbstractPublishPlugin}[49],qr/publishment/);
like($desc{'EAGLE-471'},qr/NotSerializableException: java\.util\.concurrent\.ThreadPoolExecutor/);
like($old{AlertBolt}[103],qr/ExecutorService executors = Executors\.newFixedThreadPool/);
like($new{AlertBolt}[133],qr/ExecutorService executors = SingletonExecutor/);
like($new{PolicyDefinition}[35],qr/Length\(min = 1, max = 50/);
like($new{MetadataResource}[210],qr/addPolicy\(\@Valid PolicyDefinition/);
like($desc{'CARBONDATA-2016'},qr/java\.lang\.Long cannot be cast to java\.lang\.Integer/);
like($old{RestructureUtil}[290],qr/DataTypes\.SHORT.*DataTypes\.INT.*DataTypes\.LONG/);
like($old{RestructureUtil}[292],qr/Long\.parseLong/);
like($new{RestructureUtil}[297],qr/Integer\.parseInt/);
like($old{AbstractQueryExecutor}[619],qr/Arrays\.sort/);
like($new{AbstractQueryExecutor}[619],qr/!queryModel\.isForcedDetailRawQuery/);
like($new{CarbonCompactionExecutor}[185],qr/ColumnDriftRawResultIterator/);
like($old{GraphExecutionUtil}[129],qr/readLine\.split\(delimiter\)/);
like($old{GraphExecutionUtil}[292],qr/\.split\(delimiter\)/);
like($new{GraphExecutionUtil}[129],qr/delimiterConverter/);
like($new{GraphExecutionUtil}[293],qr/delimiterConverter/);
my $csv='CARBONDATA-94';
my $exec_file='processing/src/main/java/org/carbondata/processing/csvload/DataGraphExecuter.java';
my $exec=source($csv,'parent',$exec_file);
like($desc{$csv},qr/validateCSV\(DataGraphExecuter\.java:139\).*validateCSVFiles\(DataGraphExecuter\.java:534\)/s);
like($exec->[534],qr/validateCSV\(/);
like($exec->[536],qr/model\.getCsvDelimiter/);
like($exec->[131],qr/if \(!checkCSVAndRequestedTableColumns\(/);
like($exec->[93],qr/return GraphExecutionUtil\.checkCSVAndRequestedTableColumns\(/);
like($exec->[132],qr/LOGGER\.error/);
like($exec->[136],qr/throw new DataLoadingException/);
like($exec->[139],qr/f\.getName/);
like($old{GraphExecutionUtil}[308],qr/return \(count == columnNames\.length\);/);
like($old{GraphExecutionUtil}[311],qr/return false;/);
like($exec->[148],qr/validateCSVFiles\(/);
like($exec->[150],qr/execute\(/);
like($exec->[205],qr/processCsvInputMeta\(/);
like($exec->[208],qr/processHadoopFileInputMeta\(/);
like($exec->[$_],qr/\.getTextInputFiles\(/) for (287,320,396,412);
unlike(join("\n",@$exec[125..141,476..538]),qr/getTextInputFiles/);
my ($l)=log_lines($desc{'CARBONDATA-2646'});
is(length($l),2000);
my $s=split_entries($l);
like($s->[0],qr/ INFO loading\.DataLoadExecutor:/);
my $owner='UnsafeParallelReadMergeSorterWithColumnRangeImpl';
is(scalar(grep {/ ERROR impl\.\Q$owner\E:.*set temp location:/} @$s),4);
like($old{$owner}[198],qr/LOGGER\.error\("set temp location:/);
like($new{$owner}[198],qr/LOGGER\.warn\("set temp location:/);
like($old{AgentProviderService}[336],qr/new File\(logDir, "agent\.out"\)/);
like($new{AgentProviderService}[336],qr/LOG_DIR_EXPANSION_VAR/);
like($desc{'SLIDER-905'},qr/Cannot specify node label with rack and node/);
like($old{OutstandingRequest}[213],qr/hosts,/);
like($old{OutstandingRequest}[217],qr/labelExpression\);/);
like($new{OutstandingRequest}[210],qr/nodeLabels = null/);
like($old{SliderClient}[1591],qr/Deleted package/);
like($new{SliderClient}[1591],qr/Deleted package/);
my $py='slider-agent/src/main/python/agent';
like(source('SLIDER-1236','parent',"$py/Controller.py")->[635],qr/time\.sleep\(self\.netutil\.HEARTBEAT_IDDLE_INTERVAL_SEC\)/);
like(source('SLIDER-1236','fix',"$py/Controller.py")->[635],qr/time\.sleep\(self\.netutil\.HEARTBEAT_START_DELAY_SEC\)/);
like(source('SLIDER-1236','parent',"$py/NetUtil.py")->[29],qr/INTERVAL_SEC = 10/);
like(source('SLIDER-1236','fix',"$py/NetUtil.py")->[30],qr/START_DELAY_SEC = 0\.01/);
done_testing;

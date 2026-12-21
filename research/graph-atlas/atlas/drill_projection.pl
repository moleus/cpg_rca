use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(digest);
use AtlasTables qw(rows);
use DrillProjection qw(projection_report);
use JSON::PP;
use Time::HiRes qw(usleep);

my ($cache)=@ARGV;
die "expected fourteenth cache" unless defined $cache;
my %need=map {$_->{issue}=>$_} grep {$_->{repo} eq 'drill'} rows('results/fourteenth-pairs.csv');
die 'intake' unless keys(%need)==130;
my (%out,%proof);
my @columns=qw(lines decoded outside paired);
for my $path (sort glob("$cache/jira/DRILL/*.json")) {
    open my $h,'-|','jq','-c','--argjson','ids',encode_json({map {$_=>1} keys %need}),
        '.issues[]|select($ids[.key])|[.key,.fields]',$path or die $!;
    while (<$h>) {
        my ($k,$fields)=@{decode_json($_)};
        die $k if exists $out{$k} || digest($fields) ne $need{$k}{fields_sha256};
        my $text=$fields->{description}//'';
        my ($stats,$events)=projection_report($text);
        $out{$k}=join(',',$k,@$stats{@columns});
        if ($k eq 'DRILL-6764') {
            die "$k tuple" unless grep {$_->{width}==3 && join(' ',@{$_->{columns}}) eq '2 3'
                && join(' ',@{$_->{source}}) eq '0 1 3'} @$events;
            $proof{$k}=1;
        }
        if ($k eq 'DRILL-3245') {
            my @headers=$text=~/^Caused by: java\.lang\.RuntimeException: ([^\r\n]+)\r?$/mg;
            die "$k headers" unless @headers==1;
            $proof{$k}=$headers[0];
        }
    }
    close $h or die $!;
    usleep 80000;
}
die 'missing observations' unless keys(%out)==130 && keys(%proof)==2;
sub java {
    my ($k,$rev,$file)=@_;
    my $sha=$need{$k}{$rev};
    die $sha unless $sha=~/^[0-9a-f]{40}$/;
    my $dir='exec/java-exec/src/main/java/org/apache/drill/exec';
    open my $h,'-|','git','--no-lazy-fetch',"-C","$cache/drill.git",'cat-file','blob',
        "$sha:$dir/$file.java" or die $!;
    my @lines=<$h>;
    close $h or die "$k $rev";
    return @lines;
}
my $aggregate='expr/fn/impl/AggregateErrorFunctions';
my @before=java('DRILL-3245','parent',$aggregate);
my @after=java('DRILL-3245','fix',$aggregate);
my $needle='throw new RuntimeException("'.$proof{'DRILL-3245'}.'");';
my @matching=grep {index($before[$_-1],$needle)>=0} 1..@before;
die 'throw sites' unless join(' ',@matching) eq '40 67' && !grep {index($_,$needle)>=0} @after;
my $visitor='planner/sql/handlers/ComplexUnnestVisitor';
my $old=join('',java('DRILL-6764','parent',$visitor));
my $new=join('',java('DRILL-6764','fix',$visitor));
die 'projection' unless $old=~/topProjectExpressions\.add\(\s*builder.*?topProjectExpressions\.size\(\) \+ 1\)/ &&
    $new=~/rightStartIndex = left\.getRowType\(\)\.getFieldList\(\)\.size\(\) \+ 1;/ &&
    $new=~/topProjectExpressions\.addAll\(right\.getRowType\(\)\.getFieldList\(\)\.stream\(\)\s*\.map\(.*?field\.getIndex\(\) \+ rightStartIndex/;
print join(',', 'issue', @columns),"\n";
print "$out{$_}\n" for sort keys %out;

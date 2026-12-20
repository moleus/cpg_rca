use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

my $path='phoenix-core/src/main/java/org/apache/phoenix/schema/MetaDataClient.java';
my $id='PHOENIX-4289';
my $r=index_by('results/twelfth-pairs.csv','issue')->{$id};
my $mirror=shift or die "expected phoenix mirror";
my @git=('git','--no-lazy-fetch','-C',$mirror);
sub read_git {
    open my $h,'-|',@git,@_ or die $!;
    local $/;
    my $text=<$h>;
    close $h or die "@_";
    return $text;
}
sub source {
    my ($rev, $hash)=@_;
    die $rev unless read_git('rev-parse',"$rev:$path") eq "$hash\n";
    return read_git('cat-file','blob',$hash);
}

my $old=source($r->{parent},'0ce424697aceb35740c4a898236d2a8c24ef1437');
my $new=source($r->{fix},'701633b425e712b65ef9911140c5894169a0ded0');
for my $text ($old,$new) {
    die "update" unless $text =~ /updateStatisticsStmt\.updateColumns\(\).*?updateStatisticsInternal\(table\.getPhysicalName\(\).*?updateStatisticsStmt\.updateIndex\(\)/s;
    die "local families" unless $text =~ /PName physicalName = table\.getPhysicalName\(\);\s*List<byte\[\]> localCFs = MetaDataUtil\.getLocalIndexColumnFamilies/;
    die "key" unless $text =~ /PHYSICAL_NAME .*?physicalName\.getString\(\).*?COLUMN_FAMILY\s*\+ " IS NULL AND " \+ LAST_STATS_UPDATE_TIME/s;
    die "time" unless $text =~ /msSinceLastUpdate = rs\.getLong\(1\) - rs\.getLong\(2\);.*?if \(msSinceLastUpdate >= msMinBetweenUpdates\)/s;
}
die "old" unless $old =~ /updateStatisticsInternal\(physicalName, table, updateStatisticsStmt\.getProps\(\), localCFs\);/ && $old !~ /checkLastStatsUpdateTime/;
die "new" unless $new =~ /updateStatisticsInternal\(physicalName, table, updateStatisticsStmt\.getProps\(\), localCFs, false\);/
    && $new =~ /msSinceLastUpdate = Long\.MAX_VALUE;\s*if \(checkLastStatsUpdateTime\)/;
my @old=split /\n/,$old;
die "edited region" unless $old[1978] =~ /useStatsForParallelization/;
my @top=grep {$_->{issue} eq $id && $_->{model} eq 'flow' && $_->{target}} rows('whole/results/choice/twelfth/top.tsv');
die "unexpected top" unless @top==1 && $top[0]{method} eq "$path:1765-2696 createTableInternal" && $top[0]{rank}==9;
sub permitted {
    my ($check,$age,$threshold)=@_;
    return !$check || $age eq 'absent' || $age>=$threshold ? 1 : 0;
}
print "local_family,table_first,existing_age,elapsed,threshold,parent_collects,fixed_collects\n";
for my $local (0,1) {
    for my $first (0,1) {
        for my $age ('absent',3,10) {
            for my $elapsed (0,9,10,11) {
                my $threshold=10;
                my $last=$first && permitted(1,$age,$threshold) ? 0 : $age;
                my $now=$last eq 'absent' ? $last : $last+$elapsed;
                my $parent=permitted(1,$now,$threshold);
                my $fixed=permitted(!$local,$now,$threshold);
                die "unrelated path" if !$local && $parent!=$fixed;
                print join(',', $local,$first,$age,$elapsed,$threshold,$parent,$fixed),"\n";
            }
        }
    }
}

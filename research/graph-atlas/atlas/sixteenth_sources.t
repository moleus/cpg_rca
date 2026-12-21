use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use JSON::PP;
use Digest::SHA;
chdir "$FindBin::Bin/.." or die $!;
my $base='results/sixteenth';
open my $lock,'<',"$base-lock.sha256" or die $!;
my %locked;
while (<$lock>) {
    chomp;
    my ($sum,$file)=split /  /;
    die $file if $locked{$file}++;
    open my $h,'<:raw',$file or die "$file $!";
    is(Digest::SHA->new(256)->addfile($h)->hexdigest,$sum,$file);
    close $h or die $!;
}
close $lock or die $!;
is_deeply([sort keys %locked],[sort qw(sixteenth.json whole/results/transfer/policy.json whole/results/body/future/weights.csv whole/results/any-edit/future/weights.csv atlas/failure_signals.py whole/transfer.py)],'registered inputs');
open my $f,'<','sixteenth.json' or die $!;
my $pins=decode_json(do { local $/; <$f> });
close $f or die $!;
my $cohort=index_by("$base-cohort.csv",'prefix');
my $links=index_by("$base-link.csv",'prefix');
my @fields=qw(issues with_logs unique_link_with_logs chronological production_change);
my (%sum,%count,%repo,%ids);
my @tables=map {index_by("$base-$_.csv",'issue')} qw(census overlap observations opaque);
for my $p (rows("$base-pairs.csv")) {
    my $k=$p->{issue};
    my ($prefix)=$k=~/^([A-Z]+)-\d+$/;
    my $r=$p->{repo};
    my ($t,$o,$v,$u)=map {delete $_->{$k}} @tables;
    die $k if grep {!$_ || $_->{repo} ne $r} ($t,$o,$v,$u);
    die $k if grep {$_->{dataset} ne 'sixteenth'} ($t,$v,$u);
    die "$k link" unless $pins->{$prefix}[0] eq $r && $p->{links}==1 && $p->{strict}==1
        && $p->{logs}>0 && $p->{logs}==$v->{lines} && $p->{files}>0 && $p->{files}>=$o->{blobs};
    die "$k parent" unless $t->{parent} eq $p->{parent};
    for my $h ($t->{parent},$t->{tree},$p->{fix}) {
        die "$k object" unless $h=~/^[0-9a-f]{40}$/ && !$ids{$h}++;
    }
    for my $h ($p->{fields_sha256},$t->{java_manifest_sha256}) {
        die "$k digest" unless $h=~/^[0-9a-f]{64}$/ && !$ids{$h}++;
    }
    die "$k overlap" if grep {length $o->{$_}} qw(raw words source within_raw within_words within_source);
    die "$k tree" if !$t->{regular_java} || $t->{nonregular_java} || $t->{links} || $t->{submodules};
    ++$count{$prefix};
    ++$repo{$r};
    $sum{java}+=$t->{regular_java};
    $sum{lines}+=$v->{lines};
    $sum{files}+=$p->{files};
    $sum{blobs}+=$o->{blobs};
}
for my $prefix (sort keys %$pins) {
    my $a=delete $cohort->{$prefix};
    my $b=delete $links->{$prefix};
    die $prefix unless $a && $b && $a->{issues}==$b->{issues} && $a->{fields_sha256}=~/^[0-9a-f]{64}$/
        && $b->{repo} eq $pins->{$prefix}[0] && $b->{production_change}==($count{$prefix}//0);
    $sum{pages}+=$a->{pages};
    my $last=$b->{issues};
    for my $f (@fields) {
        die "$prefix $f" if $last<$b->{$f};
        $last=$b->{$f};
        $sum{$f}+=$last;
    }
}
ok(!scalar(grep {keys %$_} @tables,$cohort,$links),'every table joins');
is_deeply([scalar(keys %$pins),scalar(keys %repo),@sum{qw(pages),@fields,qw(java lines files blobs)}],
    [7,6,8,2515,85,32,32,27,59796,185,62,62],'all projects, zero link included');
done_testing();

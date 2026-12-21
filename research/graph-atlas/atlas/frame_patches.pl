use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(production);
require "$FindBin::Bin/witness_hunks.pl";

my $dir=shift or die 'expected patch cache';
my $root='whole/results/original-witness';
my $pairs=index_by('results/original-pairs.csv','issue');
my $edits=index_by('results/changes-dev.csv','issue');
my %review=map { $_->{issue}=>$_->{mechanism} } map { rows("$_-reviews.csv") } qw(flink zookeeper original);
my %frames;
for my $f (rows('results/stack-original.tsv')) {
    $frames{join('/',@$f{qw(issue stem method)})}{$f->{line}}=1;
}
my %labels=map {join('/',@$_{qw(issue method)})=>1} rows("$root/paths.csv.gz");
my %methods;
for my $r (rows("$root/roots.csv.gz")) {
    my ($q,$m)=@$r{qw(issue method)};
    my ($file,$lo,$hi,$name)=$m=~m{^(.+\.java):(\d+)-(\d+) (.+)$};
    die "$q method $m" unless $file;
    my ($stem)=$file=~m{(?:^|/)([^/]+)\.java$};
    for my $l (keys %{$frames{"$q/$stem/$name"}//{}}) {
        next unless $lo<=$l && $l<=$hi;
        push @{$methods{$q}{"$stem/$name/$l"}},[$r,$file,$lo,$hi,$l];
    }
}
my @columns=qw(frames unique labelled production excluded touched labelled_edit production_unlabelled excluded_edit test_tree exact_line insert_only);
print join(',',qw(issue strict assessed),@columns),"\n";
my $checked=0;
for my $q (sort keys %$pairs) {
    my $sha=$edits->{$q}{patch_sha256};
    my $valid=$review{$q} ne 'unassessed';
    die "$q digest" if $valid && $sha!~/^[0-9a-f]{64}$/;
    my $h=$valid ? read_hunks("$dir/$q.diff",$sha) : {};
    $checked++ if $valid;
    my %n;
    for my $key (keys %{$methods{$q}//{}}) {
        $n{frames}++;
        my $list=$methods{$q}{$key};
        next unless @$list==1;
        $n{unique}++;
        my ($r,$file,$lo,$hi,$line)=@{$list->[0]};
        my $gold=$labels{"$q/$r->{method}"};
        my $prod=production($file);
        $n{labelled}++ if $gold;
        $n{$prod?'production':'excluded'}++;
        next unless $valid;
        my ($old,$add)=(0,0);
        for my $range (@{$h->{$file}//[]}) {
            my ($pos,$size)=@$range;
            if ($size) {
                ++$old if $pos<=$hi && $pos+$size>$lo;
            } else {
                ++$add if $lo<=$pos && $pos<$hi;
            }
        }
        next unless $old || $add;
        $n{touched}++;
        $n{$gold ? 'labelled_edit' : $prod ? 'production_unlabelled' : 'excluded_edit'}++;
        $n{test_tree}++ if !$gold && !$prod && $file=~m{(?:^|/)src/test/};
        my ($exact)=boundaries($h->{$file},$line,$lo,$hi);
        $n{exact_line}++ if $exact;
        $n{insert_only}++ unless $old;
    }
    print join(',',$q,$pairs->{$q}{strict},0+!!$valid,
        map {$valid || $_=~/^(?:frames|unique|labelled|production|excluded)$/ ? ($n{$_}//0) : ''} @columns),"\n";
}
die "patch count $checked" unless $checked==265 && keys(%$pairs)==271;

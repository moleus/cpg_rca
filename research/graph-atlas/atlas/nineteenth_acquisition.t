use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(load_json);
use List::Util qw(sum);

sub table { return rows("results/nineteenth-$_[0].csv") }
sub totals {
    my ($rows,@fields)=@_;
    return [map {my $f=$_; sum map {0+($_->{$f}||0)} @$rows} @fields];
}
my $pins=load_json('nineteenth.json');
my $groups=index_by('results/next-projects.csv','prefix');
my ($counts,$excluded,$keys)=map {index_by("results/nineteenth-$_.csv",'prefix')} qw(cohort exclusions keys);
my @link=table('link');
my @steps=qw(issues with_logs unique_link_with_logs chronological production_change);
is_deeply([sort map {$_->{prefix}} @link],[sort keys %$pins],'full roster');
is_deeply(totals(\@link,@steps),[21748,605,212,209,65],'all');
my @main=grep {$groups->{$_->{prefix}}{scope} eq 'separate'} @link;
is_deeply(totals(\@main,@steps),[17828,550,182,179,45],'separate');
is_deeply([scalar @main, scalar grep {$_->{production_change}} @main],[28,12],'separate projects');
is_deeply(totals([values %$counts],qw(pages)),[65],'all pages');
is_deeply(totals([values %$excluded],qw(no_match several early accepted no_java excluded_paths additions_deletions added_files deleted_files identical_moves)),
    [362,31,3,65,132,11,1,1,0,0],'exclusions');
my $src=index_by('results/nineteenth-census.csv','issue');
my $pairs=index_by('results/nineteenth-pairs.csv','issue');
my (%used,%num,%repeats,%earlier);
my @data=map {index_by("results/nineteenth-$_.csv",'issue')} qw(overlap observations opaque);
for my $tab ($src,@data) {
    is_deeply([sort keys %$tab],[sort keys %$pairs],'all reports retained');
}
for my $id (sort keys %$pairs) {
    my $pair=$pairs->{$id};
    my ($p)=split /-/,$id;
    my $repo=$pins->{$p}[0];
    ++$num{$p};
    die $id if grep {$_->{$id}{repo} ne $repo} ($pairs,$src,@data);
    die $id if $used{$pair->{fix}}++ || !$pair->{strict} || $pair->{links}!=1 || !$pair->{files} ||
        !$pair->{logs} || $pair->{logs}!=$data[1]{$id}{lines} || $pair->{parent} ne $src->{$id}{parent};
    for my $h (qw(parent fix)) {die $id unless $pair->{$h}=~/^[a-f0-9]{40}$/}
    for my $f ($pair->{fields_sha256},$src->{$id}{java_manifest_sha256}) {die $id unless $f=~/^[a-f0-9]{64}$/}
    my $o=$data[0]{$id};
    for my $kind (qw(raw words source)) {
        $earlier{"$id $kind"}=$o->{$kind} if $o->{$kind};
        $repeats{"$id $kind"}=$o->{"within_$kind"} if $o->{"within_$kind"};
    }
}
for my $r (@link) {
    my $p=$r->{prefix};
    my $a=delete $counts->{$p};
    my $x=delete $excluded->{$p};
    my $k=delete $keys->{$p};
    die $p unless $a && $x && $k && grep {$_ eq $p} split / /,$k->{keys};
    die $p unless $r->{repo} eq $pins->{$p}[0] && $a->{issues}==$r->{issues} && $a->{pages}>=1 &&
        $a->{fields_sha256}=~/^[a-f0-9]{64}$/ && $x->{accepted}==($num{$p}//0) && $x->{accepted}==$r->{production_change} &&
        $x->{no_match}+$x->{several}+$r->{unique_link_with_logs}==$r->{with_logs} &&
        $r->{chronological}+$x->{early}==$r->{unique_link_with_logs} &&
        $x->{no_java}+$x->{excluded_paths}+$x->{additions_deletions}+$x->{accepted}==$r->{chronological};
}
is(scalar(keys %$counts)+scalar(keys %$excluded)+scalar(keys %$keys),0,'no unknown projects');
is_deeply(\%earlier,{'XBEAN-190 raw'=>'MYFACES-2149','XBEAN-190 words'=>'MYFACES-2149'},'earlier overlap');
is_deeply(\%repeats,{'ARROW-401 words'=>'ARROW-402','ARROW-402 words'=>'ARROW-401'},'within project');
my @all=values %$src;
my @first=grep {my ($p)=split /-/,$_->{issue}; $groups->{$p}{scope} eq 'separate'} @all;
my @columns=qw(regular_java nonregular_java links submodules);
is_deeply(totals(\@all,@columns),[119201,7,46,8],'complete manifests');
is(scalar @first,45,'separate pairs');
is_deeply(totals(\@first,'regular_java'),[43410],'separate files');
my @linked=table('linked');
my $nested=load_json('results/nineteenth-nested.json');
my %nested=map {join('/',@$_)=>1} values %$nested;
my %seen;
for my $r (@linked) {
    die $r->{path} if !$src->{$r->{issue}} || $seen{$r->{issue}}{$r->{path}}++;
    if ($r->{mode} eq '160000') {
        die 'module' unless delete $nested{"$r->{target}/$r->{object}"};
    } elsif ($r->{mode} eq '120000') {
        if ($r->{path}=~/\.java$/) {
            die 'alias' unless $r->{regular_java}==1 && $r->{target} eq 'core/sql/src/main/java/org/trafodion/sql/TrafConfiguration.java'
                && $r->{target_id}=~/^[0-9a-f]{40}$/;
        }
    } else {die $r->{mode}}
}
is(scalar keys %nested,0,'all nested tips');
is(scalar @linked,54,'all nonregular entries');
is_deeply(totals([grep {$_->{mode} eq '160000'} @linked],qw(entries regular_java)),[803,0],'nested trees');
is_deeply(totals([grep {$_->{mode} eq '120000'} @linked],'regular_java'),[7],'seven aliases');
my @renamed=table('renamed');
is(scalar @renamed,17,'logs in renamed projects');
is_deeply(totals(\@renamed,qw(verified chronological production_change)),[13,5,5],'secondary links');
is_deeply([sort map {$_->{issue}} grep {$_->{production_change}} @renamed],
    [qw(CAUSEWAY-1551 CAUSEWAY-1600 CAUSEWAY-435 CAUSEWAY-843 CAUSEWAY-947)],'separate diagnostics');
my @extra=sort map {$_->{issue}} grep {$_->{production_change}} @renamed;
my @legacy=map {index_by("results/nineteenth-legacy-$_.csv",'issue')} qw(pairs census overlap observations opaque);
for my $tab (@legacy) {
    is_deeply([sort keys %$tab],\@extra,'five restored reports');
    die 'mixed groups' if grep {exists $pairs->{$_} || $tab->{$_}{repo} ne 'causeway'} @extra;
}
my %seen_rev=map {($_->{parent}=>1,$_->{fix}=>1)} values %$pairs;
for my $id (@extra) {
    my ($pair,$tree,$check,$obs)=map {$_->{$id}} @legacy;
    die $id unless $pair->{strict} && $pair->{links}==1 && $pair->{files} && $pair->{logs} && $pair->{logs}==$obs->{lines};
    die $id if $pair->{parent} ne $tree->{parent} || grep {$seen_rev{$_}++} ($pair->{parent},$pair->{fix});
    die $id if grep {length $check->{$_}} qw(raw words source within_raw within_words within_source);
}
is_deeply(totals([values %{$legacy[1]}],@columns),[21168,0,0,0],'extra trees counted separately');
done_testing();

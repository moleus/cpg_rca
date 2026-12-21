use strict;
use warnings FATAL => 'all';
use Test::More;
use Digest::SHA;
use List::Util qw(sum);
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(load_json);
use Cohort ();
chdir "$FindBin::Bin/.." or die $!;
sub digest {
    open my $h,'<:raw',$_[0] or die $!;
    my $sha=Digest::SHA->new(256)->addfile($h)->hexdigest;
    close $h or die $!;
    return $sha;
}
my $lock='results/eighteenth-lock.sha256';
is(digest($lock),'70fbbc6b8cd561440c86e87841ad039a85bdbbb30c144bf6582517d6a687e69f','policy lock');
open my $f,'<',$lock or die $!;
while (<$f>) {
    my ($sha,$name)=/^([0-9a-f]{64})  (\S+)$/ or die $_;
    is(digest($name),$sha,$name);
}
close $f or die $!;
is(digest('eighteenth.json'),digest('results/prospective-projects.json'),'unchanged projects');
my $pins=load_json('eighteenth.json');
is(scalar keys %$pins,17,'pinned repositories');
is(Cohort::size('eighteenth','eighteenth.json','results'),35,'all linked cases');
my @p=rows('results/eighteenth-cohort.csv');
my @s=rows('results/eighteenth-link.csv');
is_deeply([map { my $k=$_; sum(map {$_->{$k}} @p) } qw(issues pages)],[7983,29],'collection');
is_deeply([map { my $k=$_; sum(map {$_->{$k}} @s) } qw(with_logs unique_link_with_logs chronological production_change)],
    [363,182,180,35],'linking');
my ($cases,$manifest,$overlap,$logs,$ids)=map {index_by("results/eighteenth-$_.csv",'issue')}
    qw(pairs census overlap observations opaque);
my (%parent,%repo,%links,%other,%prior,%within);
my @files;
my ($lines,$singles,$timed,$separate,$count)=(0)x5;
for my $k (sort keys %$cases) {
    my ($r,$m,$o,$l,$i)=($cases->{$k},map {delete $_->{$k}} $manifest,$overlap,$logs,$ids);
    my $p=$r->{repo};
    die "$k key" if grep {!$_ || $_->{repo} ne $p} ($m,$o,$l,$i);
    die "$k dataset" if grep {$_->{dataset} ne 'eighteenth'} ($m,$l,$i);
    die "$k identity" unless $r->{parent} eq $m->{parent} && !$parent{$m->{parent}}++
        && $m->{tree}=~/^[0-9a-f]{40}$/ && $m->{java_manifest_sha256}=~/^[0-9a-f]{64}$/
        && $m->{regular_java}>0 && $m->{regular_java}<=$m->{entries} && $o->{blobs}>0;
    $repo{$p}=1;
    push @files,$m->{regular_java};
    $links{$k}=$m->{links} if $m->{links};
    $other{$k}=1 if $m->{nonregular_java} || $m->{submodules};
    for my $mode (qw(raw words source)) {
        $prior{"$k/$mode"}=$o->{$mode} if $o->{$mode};
        $within{"$k/$mode"}=$o->{"within_$mode"} if $o->{"within_$mode"};
    }
    die "$k observation" unless $r->{logs}==$l->{lines};
    $lines+=$l->{lines};
    ++$singles if $l->{lines}==1;
    $timed+=$i->{timed_ids};
    if ($k=~/^(ACE|BIGTOP|CLOUDSTACK|FOP|HTRACE|TUSCANY)-/) {
        ++$count;
        $separate+=$m->{regular_java};
    }
}
is_deeply([map {scalar keys %$_} $manifest,$overlap,$logs,$ids],[0,0,0,0],'no extra records');
is_deeply([scalar(keys %repo),sum(@files),$count,$separate],[9,59708,28,56163],'project split before primary eligibility');
is_deeply(\%links,{'HTRACE-372'=>1},'link in web resources');
is_deeply(\%other,{},'no nonregular Java files or submodules');
is_deeply(\%prior,{'TUSCANY-2498/raw'=>'SUREFIRE-735','TUSCANY-2498/words'=>'SUREFIRE-735'},'previous evidence');
is_deeply(\%within,{},'no within-project overlap');
is_deeply([$lines,$singles,$timed],[129,19,0],'sparse observation counts');
my $rejected=index_by('results/eighteenth-exclusions.csv','prefix');
is_deeply([sort keys %$rejected],[sort keys %$pins]);
for my $s (@s) {
    my $k=$s->{prefix};
    my $r=$rejected->{$k};
    die "$k partition" unless $s->{repo} eq $r->{repo} && $s->{with_logs}==$r->{with_logs}
        && $s->{with_logs}==$s->{unique_link_with_logs}+$r->{no_match}+$r->{several}
        && $s->{unique_link_with_logs}==$s->{chronological}+$r->{early}
        && $s->{chronological}==sum(@$r{qw(accepted no_java excluded_paths additions_deletions)})
        && $r->{accepted}==$s->{production_change}
        && $r->{added_files}==$r->{identical_moves} && $r->{deleted_files}==$r->{identical_moves};
}
is_deeply([map {my $f=$_; sum(map {$_->{$f}} values %$rejected)}
    qw(no_match several early accepted no_java excluded_paths additions_deletions identical_moves)],
    [157,24,2,35,137,7,1,22],'exclusion counts');
is_deeply([@{$rejected->{BIGTOP}}{qw(no_java excluded_paths accepted)}],[126,2,0]);
my $dir='whole/results/eighteenth';
my $content=index_by("$dir/source-content.csv",'issue');
my $history=index_by("$dir/histories.csv",'repo');
my $blobs=index_by("$dir/blobs.csv",'repo');
my %seen;
is_deeply([sort keys %$content],[sort keys %$cases]);
is_deeply([sort keys %$history],[sort keys %repo]);
is_deeply([sort keys %$blobs],[sort keys %repo]);
for my $m (rows('results/eighteenth-census.csv')) {
    my ($k,$p)=@$m{qw(issue repo)};
    my $r=$content->{$k};
    my $pin=$pins->{$history->{$p}{prefix}};
    die "$k blob" unless $pin->[0] eq $p && $pin->[1] eq $history->{$p}{head} && $r->{repo} eq $p
        && $r->{parent} eq $m->{parent} && $r->{tree} eq $m->{tree} && $r->{manifest} eq $m->{java_manifest_sha256}
        && $r->{paths}==$m->{regular_java} && $r->{bytes}>0 && $r->{path_content_sha256}=~/^[0-9a-f]{64}$/;
    ++$seen{$p}{reports};
    $seen{$p}{paths}+=$r->{paths};
}
for my $p (sort keys %repo) {
    is_deeply([@{$seen{$p}}{qw(reports paths)}],[@{$blobs->{$p}}{qw(reports java_occurrences)}],$p);
}
is(sum(map {$_->{bytes}} values %$content),297502404,'parent file bytes');
done_testing;

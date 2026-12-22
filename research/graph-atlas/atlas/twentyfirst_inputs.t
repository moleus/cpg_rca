use strict;
use warnings FATAL => 'all';
use Test::More;
use File::Temp qw(tempdir);
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(load_json);
use Digest::SHA qw(sha256_hex);
chdir "$FindBin::Bin/.." or die $!;
sub raw {
    open my $h,'<:raw',$_[0] or die "$_[0] $!";
    local $/;
    return <$h>;
}
my $reader=tempdir(CLEANUP=>1).'/reader';
is(system($^X,'atlas/stage_twentyfirst.pl',$reader),0,'fresh reader');
for my $name (qw(project_keys.sh check_inputs.pl project_census.pl project_observations.pl link_metadata.pl linked_trees.pl renamed_projects.pl excluded_changes.pl intake_boundary.pl history_membership.pl file_graph.pl)) {
    like(raw("$reader/$name"),qr/twentyfirst/,$name);
}
like(raw("$reader/check_inputs.pl"),qr/nineteenth => 70, twentieth => 39/);
like(raw("$reader/history_membership.pl"),qr/==5071/);
for my $name (qw(overlap pairs)) {
    my $rows=index_by("$reader/results/nineteenth-$name.csv",'issue');
    is(scalar keys %$rows,70);
}
open my $blind,'-|',$^X,'atlas/blind21.pl' or die $!;
my $code=join('',<$blind>);
close $blind or die 'blind';
is(sha256_hex($code),'ce341ed28e80e184c49f1642df44e17c8f03ba185fc47dcf43bacf5e5f1f8704','scorer');
is(raw('twentyfirst.json'),raw('results/reserve21.json'),'pinned set');
my $pins=load_json('twentyfirst.json');
my $keys=index_by('results/twentyfirst-keys.csv','prefix');
my $members=index_by('results/twentyfirst-membership.csv','prefix');
my (%ids,%heads,%covered,%names);
for my $w (qw(nineteenth twentieth twentyfirst)) {
    for my $r (rows("results/$w-keys.csv")) {
        die "$w id" if $ids{$r->{id}}++;
        for my $p (split / /,$r->{keys}) {
            die "$w alias" if $names{$p}++;
        }
    }
}
my $roots=raw('results/twentyfirst-roots.csv');
is(index($roots,raw('results/twentieth-roots.csv')),0,'prior roots');
for my $r (rows('results/twentyfirst-roots.csv')) {
    if ($r->{wave} eq 'twentyfirst') {
        die 'common root' if exists $heads{$r->{root}};
        my $p=$r->{prefix};
        die $p unless $pins->{$p}[0] eq $r->{repo} && $pins->{$p}[1] eq $r->{pin};
        ++$covered{$p};
    }
    $heads{$r->{root}}++;
}
my $commits=0;
for my $p (sort keys %$pins) {
    my $m=delete $members->{$p};
    my $key=delete $keys->{$p};
    die $p unless $m->{repo} eq $pins->{$p}[0] && $covered{$p} && $key->{keys}=~/\b\Q$p\E\b/;
    die $p if grep {$_} @$m{qw(earlier peer archive)};
    $commits+=$m->{commits};
}
is_deeply([scalar(keys %$keys),scalar(keys %$members),scalar(keys %covered),$commits],[0,0,60,111499]);
if (my $root=$ENV{ARCHIVE_INPUTS}) {
    my $path="$root/twentyfirst-history.csv";
    is(sha256_hex(raw($path)),'aafb8936c618b802064ba090474f00898edf7c01a3675ae250efb71f3a20c38f');
    my $ledger=index_by($path,'issue');
    is(scalar keys %$ledger,5071);
    for my $r (rows('results/twentieth-pairs.csv')) {
        is($ledger->{$r->{issue}}{fields_sha256},$r->{fields_sha256});
    }
}
my %locked;
for my $line (split /\n/,raw('results/twentyfirst-lock.sha256')) {
    my ($sum,$file)=split /  /,$line;
    die $file if $locked{$file}++;
    is(sha256_hex(raw($file)),$sum,$file);
}
for my $line (split /\n/,raw('results/twentieth-lock.sha256')) {
    my (undef,$file)=split /  /,$line;
    die $file unless $locked{$file};
}
ok($locked{$_},$_) for qw(twentyfirst-inputs.md twentyfirst.json atlas/blind21.pl atlas/families21.pl atlas/state_links.py whole/blind20.py);
done_testing;

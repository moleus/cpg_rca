use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum max);
use Cohort ();

sub table { return rows("results/twentieth-$_[0].csv") }
sub totals {
    my ($rows,@fields)=@_;
    return [map {my $f=$_; sum map {0+$_->{$f}} @$rows} @fields];
}
is(Cohort::size('twentieth','twentieth.json','results'),39);
my ($families,$keys,$boundary,$excluded)=map {index_by("results/twentieth-$_.csv",'prefix')} qw(families keys boundary exclusions);
my @link=table('link');
my @steps=qw(issues with_logs unique_link_with_logs chronological production_change);
is_deeply(totals(\@link,@steps),[8168,246,126,125,39]);
my @main=grep {$families->{$_->{prefix}}{scope} eq 'separate'} @link;
my @audited=grep {$families->{$_->{prefix}}{audited_separate}} @link;
is_deeply(totals(\@main,@steps),[5748,200,112,112,28]);
is_deeply(totals(\@audited,@steps),[5623,199,112,112,28]);
is_deeply([scalar @main, scalar @audited, scalar grep {$_->{production_change}} @audited],[31,30,11]);
is_deeply(totals([table('cohort')],qw(pages)),[51]);
is_deeply(totals([table('membership')],qw(commits earlier peer archive)),[142671,0,0,0]);
my @roots=table('roots');
is(scalar @roots,439);
is_deeply([splice @roots,0,387],[rows('results/nineteenth-roots.csv')]);
is_deeply([sort map {"$_->{prefix} $_->{shared}"} grep {$_->{shared}} values %$families],
    ['AXIS sixth/AXIS2','IMAGING ninth/JSPWIKI']);
is_deeply(totals([values %$excluded],qw(no_match several early accepted no_java excluded_paths additions_deletions)),
    [85,35,1,39,86,0,0]);
is_deeply(totals([values %$boundary],qw(total log log_and_frame log_long log_cutoff log_selected log_selected_frame selected_cutoff no_java native other_jvm script other_only frame_only frame_unique frame_timely frame_java)),
    [8168,246,80,1,1,39,19,1,86,47,0,7,32,754,267,266,223]);
my ($pairs,$src,$over,$logs,$opaque,$frames)=map {index_by("results/twentieth-$_.csv",'issue')} qw(pairs census overlap observations opaque frames);
for my $tab ($src,$over,$logs,$opaque) {
    is_deeply([sort keys %$tab],[sort keys %$pairs]);
}
my (%parents,%links,%ids,%fix,%used,%counts,%repos);
for my $id (sort keys %$pairs) {
    my $c=$src->{$id};
    ++$parents{$c->{parent}};
    ++$fix{$pairs->{$id}{fix}};
    is($c->{parent},$pairs->{$id}{parent},$id);
    is($c->{dataset},'twentieth');
    is($logs->{$id}{lines},$pairs->{$id}{logs});
    like($c->{java_manifest_sha256},qr/^[0-9a-f]{64}$/);
    for my $r ($src,$over,$logs,$opaque) {is($r->{$id}{repo},$pairs->{$id}{repo})}
    is(join('',@{$over->{$id}}{qw(raw words source within_raw within_words within_source)}),'');
}
is(scalar keys %parents,39);
my $inventory=index_by('results/twentieth-inventory.csv','issue');
is_deeply([sort keys %$inventory],[sort keys %$src]);
is_deeply(totals([values %$inventory],qw(java native jvm scripts other links unresolved submodules directories nodes edges)),
    [135937,14720,848,25038,157672,12,0,0,90803,425069,425042]);
for my $k (sort keys %$src) {
    my $r=$inventory->{$k};
    is_deeply([@$r{qw(repo parent entries java manifest links)}],[@{$src->{$k}}{qw(repo parent entries regular_java java_manifest_sha256 links)}]);
    is(sum(@$r{qw(java native jvm scripts other links submodules)}),$r->{entries});
    is($r->{nodes},1+$r->{entries}+$r->{directories});
    is($r->{edges},$r->{entries}+$r->{directories}+$r->{links});
    like($r->{inventory},qr/^[0-9a-f]{64}$/);
}
is_deeply(totals([values %$src],qw(entries regular_java nonregular_java links submodules)),[334227,135937,0,12,0]);
is(max(map {$_->{regular_java}} values %$src),38318);
is_deeply(totals([values %$logs],qw(lines distinct_lines full_dates offset_dates repeated_threads repeated_ids)),[205,165,42,1,0,0]);
is_deeply(totals([values %$opaque],qw(with_uuid usable repeated_ids)),[0,0,0]);
for my $x (table('linked')) {
    is($x->{mode},'120000');
    ok($x->{entries} && !$x->{regular_java} && $src->{$x->{issue}});
    ++$links{$x->{issue}};
}
for my $q (keys %$src) {is($links{$q}//0,$src->{$q}{links})}
my @old=table('renamed');
is(scalar @old,3);
is_deeply([map {[@$_{qw(issue former verified all_refs)}]} grep {$_->{former}} @old],[['DAFFODIL-254','DFDL-254',1,2]]);
for my $id (sort keys %$frames) {
    my ($p)=split /-/,$id;
    my $r=$frames->{$id};
    ok(!$pairs->{$id} && !$fix{$r->{fix}}++ && $r->{repo} eq $families->{$p}{repo} && $r->{files}>0 && $r->{frame_matches}>0,$id);
    ++$counts{$p};
    ++$repos{$r->{repo}};
    ++$used{$r->{parent}};
}
is_deeply([scalar keys %$frames,scalar keys %repos,scalar keys %used],[223,19,220]);
is_deeply([sort grep {$parents{$frames->{$_}{parent}}} keys %$frames],['NETBEANS-2314']);
for my $r (@link) {
    my $p=$r->{prefix};
    my $k=$keys->{$p};
    ok($k->{id}=~/^\d+$/ && !$ids{$k->{id}}++ && grep {$_ eq $p} split / /,$k->{keys});
    my $b=$boundary->{$p};
    is($b->{frame_java},$counts{$p}//0);
    is($b->{log_selected},$families->{$p}{linked});
    is($b->{no_java},$excluded->{$p}{no_java});
    ok($b->{frame_only}>=$b->{frame_unique} && $b->{frame_unique}>=$b->{frame_timely} && $b->{frame_timely}>=$b->{frame_java});
}
done_testing();

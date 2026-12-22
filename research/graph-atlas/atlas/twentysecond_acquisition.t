use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum max);
use Cohort ();

sub table { return rows("results/twentysecond-$_[0].csv") }
sub totals {
    my ($rows,@fields)=@_;
    return [map {my $f=$_; sum map {0+$_->{$f}} @$rows} @fields];
}
is(Cohort::size('twentysecond','twentysecond.json','results'),10);
my ($families,$keys,$boundary,$excluded)=map {index_by("results/twentysecond-$_.csv",'prefix')} qw(families keys boundary exclusions);
my @link=table('link');
my @steps=qw(issues with_logs unique_link_with_logs chronological production_change);
is(scalar @link,30);
for my $lookup ($families,$keys,$boundary,$excluded) {
    is_deeply([sort keys %$lookup],[sort map {$_->{prefix}} @link]);
}
is_deeply(totals(\@link,@steps),[4046,133,24,24,10]);
my @main=grep {$families->{$_->{prefix}}{scope} eq 'separate'} @link;
my @audited=grep {$families->{$_->{prefix}}{audited_separate}} @link;
my @outside=grep {$families->{$_->{prefix}}{non_commons}} @link;
is_deeply(totals(\@main,@steps),[3668,115,14,14,3]);
is_deeply(totals(\@audited,@steps),[3668,115,14,14,3]);
is_deeply(totals(\@outside,@steps),[3664,115,14,14,3]);
is_deeply([scalar @main, scalar @audited, scalar @outside, scalar grep {$_->{production_change}} @audited],[14,14,11,3]);
is_deeply(totals([table('cohort')],qw(pages)),[35]);
is_deeply(totals([table('membership')],qw(commits earlier peer archive)),[47784,0,0,0]);
my @roots=table('roots');
is(scalar @roots,550);
is_deeply([splice @roots,0,519],[rows('results/twentyfirst-roots.csv')]);
is_deeply([grep {$_->{shared} || $_->{aliases} || $_->{related_revisions}} values %$families],[]);
is_deeply(totals([values %$excluded],qw(no_match several early accepted no_java excluded_paths additions_deletions)),
    [103,6,0,10,13,1,0]);
is_deeply(totals([values %$boundary],qw(total log log_and_frame log_long log_cutoff log_selected log_selected_frame selected_cutoff no_java native other_jvm script other_only frame_only frame_unique frame_timely frame_java unselected_java)),
    [4046,133,21,1,1,10,6,0,13,2,3,3,5,48,22,22,17,1]);
my ($pairs,$src,$over,$logs,$opaque,$frames)=map {index_by("results/twentysecond-$_.csv",'issue')} qw(pairs census overlap observations opaque frames);
for my $tab ($src,$over,$logs,$opaque) {
    is_deeply([sort keys %$tab],[sort keys %$pairs]);
}
my (%parents,%links,%ids,%fix,%used,%counts,%repos);
for my $id (sort keys %$pairs) {
    my $c=$src->{$id};
    ++$parents{$c->{parent}};
    ++$fix{$pairs->{$id}{fix}};
    is($c->{parent},$pairs->{$id}{parent},$id);
    is($c->{dataset},'twentysecond');
    is($logs->{$id}{lines},$pairs->{$id}{logs});
    like($c->{java_manifest_sha256},qr/^[0-9a-f]{64}$/);
    for my $r ($src,$over,$logs,$opaque) {is($r->{$id}{repo},$pairs->{$id}{repo})}
    is($over->{$id}{source}.$over->{$id}{within_source},'');
}
is_deeply([sort grep {$over->{$_}{raw} || $over->{$_}{words}} keys %$pairs],
    []);
is_deeply([sort grep {$over->{$_}{within_raw} || $over->{$_}{within_words}} keys %$pairs],
    []);
is(scalar keys %parents,10);
my $inventory=index_by('results/twentysecond-inventory.csv','issue');
is_deeply([sort keys %$inventory],[sort keys %$src]);
is_deeply(totals([values %$inventory],qw(java native jvm scripts other links unresolved submodules nested nested_java directories nodes edges)),
    [2725,844,0,269,1615,1,0,0,0,0,3077,8541,8532]);
for my $k (sort keys %$src) {
    my $r=$inventory->{$k};
    is_deeply([@$r{qw(repo parent entries java manifest links)}],[@{$src->{$k}}{qw(repo parent entries regular_java java_manifest_sha256 links)}]);
    is(sum(@$r{qw(java native jvm scripts other links submodules nested_java)}),$r->{entries}+$r->{nested});
    is($r->{nodes},1+$r->{entries}+$r->{nested}+$r->{directories});
    is($r->{edges},$r->{entries}+$r->{nested}+$r->{directories}+$r->{links});
    like($r->{inventory},qr/^[0-9a-f]{64}$/);
}
is_deeply(totals([values %$src],qw(entries regular_java nonregular_java links submodules)),[5454,2725,0,1,0]);
is(max(map {$_->{regular_java}} values %$src),938);
is_deeply(totals([values %$logs],qw(lines distinct_lines full_dates offset_dates repeated_threads repeated_ids)),[142,90,5,0,0,0]);
is_deeply(totals([values %$opaque],qw(with_uuid usable repeated_ids)),[0,0,0]);
for my $x (table('linked')) {
    is_deeply([@$x{qw(issue mode path target entries regular_java)}],
        ['MESOS-2161','120000','.clang-format','support/clang-format',1,0]);
    like($x->{target_id},qr/^[0-9a-f]{40}$/);
    ++$links{$x->{issue}};
}
for my $q (keys %$src) {is($links{$q}//0,$src->{$q}{links})}
my @old=table('renamed');
is(scalar @old,2);
is_deeply([map {[@$_{qw(issue former verified all_refs)}]} grep {$_->{former}} @old],[]);
for my $id (sort keys %$frames) {
    my ($p)=split /-/,$id;
    my $r=$frames->{$id};
    ok(!$pairs->{$id} && !$fix{$r->{fix}}++ && $r->{repo} eq $families->{$p}{repo} && $r->{files}>0 && $r->{frame_matches}>0,$id);
    ++$counts{$p};
    ++$repos{$r->{repo}};
    ++$used{$r->{parent}};
}
is_deeply([scalar keys %$frames,scalar keys %repos,scalar keys %used],[17,7,17]);
is_deeply([sort grep {$parents{$frames->{$_}{parent}}} keys %$frames],[]);
for my $r (@link) {
    my $p=$r->{prefix};
    my $k=$keys->{$p};
    ok($k->{id}=~/^\d+$/ && !$ids{$k->{id}}++ && grep {$_ eq $p} split / /,$k->{keys});
    my $b=$boundary->{$p};
    my $e=$excluded->{$p};
    is($r->{issues},$b->{total});
    is($r->{with_logs},$b->{log});
    is($r->{with_logs},$e->{with_logs});
    is($r->{with_logs},$e->{no_match}+$e->{several}+$r->{unique_link_with_logs});
    is($r->{unique_link_with_logs},$e->{early}+$r->{chronological});
    is($r->{chronological},$e->{no_java}+$e->{accepted}+$e->{excluded_paths}+$e->{additions_deletions});
    is($r->{production_change},$e->{accepted});
    is($r->{production_change},$b->{log_selected});
    is($b->{frame_java},$counts{$p}//0);
    is($b->{log_selected},$families->{$p}{linked});
    is($b->{no_java},$e->{no_java});
    is($b->{unselected_java},$e->{excluded_paths}+$e->{additions_deletions});
    ok($b->{frame_only}>=$b->{frame_unique} && $b->{frame_unique}>=$b->{frame_timely} && $b->{frame_timely}>=$b->{frame_java});
}
is_deeply([sort map {$_->{prefix}} grep {$_->{production_change}} @audited],[qw(ETCH GOSSIP MESOS)]);
is_deeply(totals([values %$over],qw(blobs)),[20]);
is($keys->{FOR}{id},12310000);
is($boundary->{FOR}{total},358);
open my $query,'-|',$^X,'atlas/quoted_pages.pl' or die $!;
my $code=do { local $/; <$query> };
close $query or die 'page reader';
ok(index($code,'project = \"$p\" AND')>=0);
done_testing();

use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum max);
use Cohort ();

sub table { return rows("results/twentyfirst-$_[0].csv") }
sub totals {
    my ($rows,@fields)=@_;
    return [map {my $f=$_; sum map {0+$_->{$f}} @$rows} @fields];
}
is(Cohort::size('twentyfirst','twentyfirst.json','results'),178);
my ($families,$keys,$boundary,$excluded)=map {index_by("results/twentyfirst-$_.csv",'prefix')} qw(families keys boundary exclusions);
my @link=table('link');
my @steps=qw(issues with_logs unique_link_with_logs chronological production_change);
is(scalar @link,60);
for my $lookup ($families,$keys,$boundary,$excluded) {
    is_deeply([sort keys %$lookup],[sort map {$_->{prefix}} @link]);
}
is_deeply(totals(\@link,@steps),[11302,721,295,295,178]);
my @main=grep {$families->{$_->{prefix}}{scope} eq 'separate'} @link;
my @audited=grep {$families->{$_->{prefix}}{audited_separate}} @link;
my @outside=grep {$families->{$_->{prefix}}{non_commons}} @link;
is_deeply(totals(\@main,@steps),[3107,259,100,100,58]);
is_deeply(totals(\@audited,@steps),[3107,259,100,100,58]);
is_deeply(totals(\@outside,@steps),[2539,246,95,95,56]);
is_deeply([scalar @main, scalar @audited, scalar @outside, scalar grep {$_->{production_change}} @audited],[23,23,11,6]);
is_deeply(totals([table('cohort')],qw(pages)),[72]);
is_deeply(totals([table('membership')],qw(commits earlier peer archive)),[111499,0,0,0]);
my @roots=table('roots');
is(scalar @roots,519);
is_deeply([splice @roots,0,439],[rows('results/twentieth-roots.csv')]);
is_deeply([grep {$_->{shared} || $_->{aliases} || $_->{related_revisions}} values %$families],[]);
is_deeply(totals([values %$excluded],qw(no_match several early accepted no_java excluded_paths additions_deletions)),
    [364,62,0,178,101,14,2]);
is_deeply(totals([values %$boundary],qw(total log log_and_frame log_long log_cutoff log_selected log_selected_frame selected_cutoff no_java native other_jvm script other_only frame_only frame_unique frame_timely frame_java unselected_java)),
    [11302,721,363,2,2,178,88,1,101,1,23,4,73,514,219,217,142,16]);
my ($pairs,$src,$over,$logs,$opaque,$frames)=map {index_by("results/twentyfirst-$_.csv",'issue')} qw(pairs census overlap observations opaque frames);
for my $tab ($src,$over,$logs,$opaque) {
    is_deeply([sort keys %$tab],[sort keys %$pairs]);
}
my (%parents,%links,%ids,%fix,%used,%counts,%repos);
for my $id (sort keys %$pairs) {
    my $c=$src->{$id};
    ++$parents{$c->{parent}};
    ++$fix{$pairs->{$id}{fix}};
    is($c->{parent},$pairs->{$id}{parent},$id);
    is($c->{dataset},'twentyfirst');
    is($logs->{$id}{lines},$pairs->{$id}{logs});
    like($c->{java_manifest_sha256},qr/^[0-9a-f]{64}$/);
    for my $r ($src,$over,$logs,$opaque) {is($r->{$id}{repo},$pairs->{$id}{repo})}
    is($over->{$id}{source}.$over->{$id}{within_source},'');
}
is_deeply([sort grep {$over->{$_}{raw} || $over->{$_}{words}} keys %$pairs],
    [qw(DOXIA-407 MEJB-50 MINIFI-513 MINVOKER-51 NIFIREG-323)]);
is_deeply([sort grep {$over->{$_}{within_raw} || $over->{$_}{within_words}} keys %$pairs],
    [qw(MRRESOURCES-15 MRRESOURCES-35 NPANDAY-378 NPANDAY-379)]);
is(scalar keys %parents,178);
my $inventory=index_by('results/twentyfirst-inventory.csv','issue');
is_deeply([sort keys %$inventory],[sort keys %$src]);
is_deeply(totals([values %$inventory],qw(java native jvm scripts other links unresolved submodules nested nested_java directories nodes edges)),
    [92450,67,1181,15308,96366,0,0,2,4036,2029,107043,314624,314446]);
for my $k (sort keys %$src) {
    my $r=$inventory->{$k};
    is_deeply([@$r{qw(repo parent entries java manifest links)}],[@{$src->{$k}}{qw(repo parent entries regular_java java_manifest_sha256 links)}]);
    is(sum(@$r{qw(java native jvm scripts other links submodules nested_java)}),$r->{entries}+$r->{nested});
    is($r->{nodes},1+$r->{entries}+$r->{nested}+$r->{directories});
    is($r->{edges},$r->{entries}+$r->{nested}+$r->{directories}+$r->{links});
    like($r->{inventory},qr/^[0-9a-f]{64}$/);
}
is_deeply(totals([values %$src],qw(entries regular_java nonregular_java links submodules)),[203367,92450,0,0,2]);
is(max(map {$_->{regular_java}} values %$src),2516);
is_deeply(totals([values %$logs],qw(lines distinct_lines full_dates offset_dates repeated_threads repeated_ids)),[2498,1794,315,7,0,0]);
is_deeply(totals([values %$opaque],qw(with_uuid usable repeated_ids)),[10,10,2]);
for my $x (table('linked')) {
    is($x->{mode},'160000');
    is($x->{issue},'MBUILDCACHE-15');
    is($x->{target},'maven');
    is($x->{target_id},$x->{object});
    is($x->{regular_java},$x->{path} eq 'maven/maven3' ? 986 : 1043);
    ++$links{$x->{issue}};
}
for my $q (keys %$src) {is($links{$q}//0,$src->{$q}{submodules})}
my @old=table('renamed');
is(scalar @old,1);
is_deeply([map {[@$_{qw(issue former verified all_refs)}]} grep {$_->{former}} @old],[]);
for my $id (sort keys %$frames) {
    my ($p)=split /-/,$id;
    my $r=$frames->{$id};
    ok(!$pairs->{$id} && !$fix{$r->{fix}}++ && $r->{repo} eq $families->{$p}{repo} && $r->{files}>0 && $r->{frame_matches}>0,$id);
    ++$counts{$p};
    ++$repos{$r->{repo}};
    ++$used{$r->{parent}};
}
is_deeply([scalar keys %$frames,scalar keys %repos,scalar keys %used],[142,31,142]);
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
my @nested=table('modules');
is_deeply([map {$_->{path}} @nested],[qw(maven/maven3 maven/maven4)]);
is_deeply(totals(\@nested,qw(entries regular_java)),[4036,2029]);
for my $m (@nested) {
    is($m->{host},$src->{$m->{issue}}{parent});
    is($m->{repo},'maven');
    is($families->{MBUILDCACHE}{audited_separate},0);
    like($m->{java_manifest_sha256},qr/^[0-9a-f]{64}$/);
    like($m->{tree},qr/^[0-9a-f]{40}$/);
}
done_testing();

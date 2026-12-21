use strict;
use warnings FATAL => 'all';
use Test::More;
use List::Util qw(sum);
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(load_json digest);
chdir "$FindBin::Bin/.." or die $!;
$ENV{GIT_NO_LAZY_FETCH}=$ENV{GIT_NO_REPLACE_OBJECTS}=1;
my $root='whole/results/seventeenth';
my $pairs=index_by('results/seventeenth-pairs.csv','issue');
my $census=index_by('results/seventeenth-census.csv','issue');
my $overlap=index_by('results/seventeenth-overlap.csv','issue');
my $blobs=index_by("$root/blobs.csv",'repo');
my $sources=index_by("$root/source-content.csv",'issue');
my $eligible=index_by("$root/eligibility.csv",'issue');
my $roots=index_by("$root/root-counts.csv",'issue');
my $graphs=index_by("$root/graphs.csv",qw(issue view));
my %audit=map {$_=>index_by("$root/$_-audit.csv",'issue')} qw(prior all);
my @ids=sort keys %$pairs;
is(scalar @ids,81);
for my $t ($sources,$census,$eligible,$roots,$overlap,values %audit) {
    is_deeply([sort keys %$t],\@ids,'paired manifests');
}
is(scalar keys %$graphs,162,'two views for every report');
my (%paths,%content,%flags,%count);
for my $q (@ids) {
    my ($p,$s,$r,$o,$e,$c)=map {$_->{$q}} ($pairs,$sources,$roots,$overlap,$eligible,$census);
    my ($parent,$repo)=@$p{qw(parent repo)};
    my $clean=0+!(grep {length} @$o{qw(raw words source)});
    my $unique=0+!(grep {length} @$o{qw(within_raw within_words within_source)});
    my $primary=0+!!($clean && $e->{scope} eq 'remote' && $e->{strict} && !$e->{frame_gold});
    is_deeply([@$e{qw(clean primary unique)}],[$clean,$primary,$primary && $unique],"$q eligibility");
    is_deeply([@$s{qw(repo parent tree manifest paths)}],[$repo,$parent,@$c{qw(tree java_manifest_sha256 regular_java)}],"$q tree");
    is_deeply([@$r{qw(repo parent)}],[$repo,$parent],"$q roots");
    like($s->{path_content_sha256},qr/^[0-9a-f]{64}$/);
    ++$content{$s->{path_content_sha256}};
    $paths{$repo}+=$s->{paths};
    ++$count{$repo};
    $flags{$_}+=$e->{$_} for qw(primary clean unique);
    for my $view (qw(prior all)) {
        my $g=$graphs->{"$q/$view"};
        my $a=$audit{$view}{$q};
        is_deeply([@$g{qw(repo parent tree manifest parsed)}],[@$s{qw(repo parent tree manifest paths)}],"$q/$view sources");
        is($g->{sourceInvocations},sum(map {$g->{$_} // 0} qw(siteSource siteOther siteUncertain unvisitedSites)),"$q/$view invocation balance");
        is($a->{pool},$a->{prior}+$a->{added},"$q/$view previous and new");
        for my $pair ([qw(logger anchors),6],[qw(stack stack),10],[qw(frames lines),0]) {
            my ($from,$to,$cap)=@$pair;
            my $n=$r->{$from};
            is($a->{$to},$view eq 'prior' && $n>$cap ? $cap : $n,"$q/$view $to");
        }
        is($g->{methods},$a->{declarations},"$q/$view method population");
        is($a->{pool},$a->{declarations}+$a->{unmatched},"$q/$view complete order");
    }
}
for my $q (@ids) {
    my @cols=qw(methods boundMethods nodes edges digest tree parsed);
    is_deeply([@{$graphs->{"$q/all"}}{@cols}],[@{$graphs->{"$q/prior"}}{@cols}],"$q graph parity");
}
is(sum(map {$_->{declarations}} values %{$audit{all}}),685784);
is(scalar keys %content,81,'distinct snapshot fingerprints');
is(sum(values %paths),74413,'all Java paths in each view');
is_deeply([sort keys %paths],[sort keys %$blobs]);
for my $repo (sort keys %paths) {
    is_deeply([@{$blobs->{$repo}}{qw(reports java_occurrences)}],[$count{$repo},$paths{$repo}],$repo);
}
is(sum(map {$_->{distinct_blobs}} values %$blobs),14122,'repository object counts include after files');
is(sum(map {$_->{bytes}} values %$blobs),125563024);
my @cohort=sort grep {$eligible->{$_}{primary}} @ids;
is_deeply([@flags{qw(clean primary unique)}],[80,10,10]);
my $types=index_by('results/seventeenth-types.csv','issue');
my $wrapped=index_by('results/wrapped-seventeenth.csv','issue');
my $cases=index_by("$root/evaluation/cases.csv",'issue');
my $ranks=index_by("$root/evaluation/ranks.csv",qw(issue model));
my $receipts=index_by("$root/predictions.csv",qw(issue model));
my $compiler=index_by("$root/compiler.csv",'issue');
my $channels=index_by("$root/channels.csv",'issue');
my $summary=index_by("$root/evaluation/summary.csv",qw(group model));
my @rules=qw(field dispatch clause);
my @models=(qw(initialized fusion registered),@rules,'union');
for my $t ($cases,$channels,$compiler,$types) {
    is_deeply([sort keys %$t],\@cohort);
}
is(scalar keys %$ranks,70);
is(scalar keys %$receipts,70);
is(scalar keys %$summary,21);
my %predicted;
for my $q (@cohort) {
    my ($c,$e,$a,$t,$b,$v)=map {$_->{$q}} ($cases,$eligible,$audit{all},$types,$compiler,$channels);
    my @cols=qw(repo unique outside gold retrieved declared_targets target_expr mapped pool values_targets receiver_targets bothcall_targets initialized);
    is_deeply([@$a{@cols}],[@$c{@cols}],"$q coverage");
    is($a->{old_rank},$e->{initialized});
    if ($e->{retrieved}) {
        is($c->{initialized},$e->{initialized});
    } else {
        is($q,'SLIDER-1236');
        is($e->{initialized},0);
        is($c->{initialized},$c->{pool});
        is($ranks->{"$q/initialized"}{tied},7583);
    }
    is($t->{prior},0+!!($c->{initialized}>0 && $c->{initialized}<=10));
    is($t->{deep},0+!!$a->{deep_receiver_targets});
    is($t->{frame_stem},0+!!($wrapped->{$q}{stem} || $wrapped->{$q}{fixed_stem}));
    is($t->{unmentioned},0+!($t->{frame_stem} || $t->{log_stem} || $t->{header_stem}));
    is($v->{invalid},0);
    is($b->{pool},$a->{pool});
    is($b->{declarations},$a->{declarations});
    is($b->{trigger},0+!!($b->{field_screen} || $b->{dispatch_screen} || $b->{clause_count}));
    is($c->{registered},$c->{fusion}) unless $v->{matched};
    my $order=$receipts->{"$q/initialized"}{candidate_order};
    like($order,qr/^[0-9a-f]{64}$/);
    for my $m (@models) {
        my $receipt=$receipts->{"$q/$m"};
        my $rank=$ranks->{"$q/$m"};
        is($receipt->{candidate_order},$order);
        is($receipt->{pool},$c->{pool});
        like($receipt->{scores},qr/^[0-9a-f]{64}$/);
        ok($receipt->{ahead}<10 && $receipt->{ahead}+$receipt->{tied}>=10);
        ok($rank->{ahead}>=0 && $rank->{tied}>0 && $rank->{rank}<=$a->{pool});
        is($rank->{ahead}+$rank->{tied},$c->{$m},"$q $m worst tie");
        is($rank->{rank},$c->{$m});
        my $hit=0+!!($c->{$m}>0 && $c->{$m}<=10);
        is($rank->{top10},$hit);
        $predicted{$q}{$m}=$hit;
    }
    for my $rule (@rules,'union') {
        next if $rule eq 'union' ? ($b->{tier1} || $b->{tier2}) : $b->{$rule};
        is($receipts->{"$q/$rule"}{scores},$receipts->{"$q/registered"}{scores},"$q $rule unchanged");
        is($c->{$rule},$c->{registered});
    }
}
for my $g (qw(primary unique outside)) {
    my @qs=grep {$g eq 'primary' || $cases->{$_}{$g}} @cohort;
    my %projects=map {$cases->{$_}{repo}=>1} @qs;
    for my $m (@models) {
        my $n=@qs;
        my $need=0;
        ++$need while 5*$need<4*$n;
        my $hits=grep {$predicted{$_}{$m}} @qs;
        my @changes;
        for my $ref (qw(initialized registered)) {
            push @changes,scalar(grep {$predicted{$_}{$m} && !$predicted{$_}{$ref}} @qs),
                scalar(grep {!$predicted{$_}{$m} && $predicted{$_}{$ref}} @qs);
        }
        is_deeply([@{$summary->{"$g/$m"}}{qw(reports repos need hits gains losses from_registered lost_registered reaches_threshold)}],
            [$n,scalar(keys %projects),$need,$hits,@changes,0+!!($hits>=$need)],"$g $m");
    }
}
done_testing;

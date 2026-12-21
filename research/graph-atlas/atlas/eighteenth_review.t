use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum min);

my $root="whole/results/eighteenth";
my $stream=index_by("$root/streams.csv",qw(issue view));
my $graphs=index_by("$root/graphs.csv",qw(issue view));
my $tree=index_by("results/eighteenth-census.csv","issue");
my $mask=index_by("$root/masks.csv","issue");
my $overlap=index_by("results/eighteenth-overlap.csv","issue");
my $elig=index_by("$root/eligibility.csv","issue");
my $families=index_by("$root/families.csv","prefix");
my $compiler=index_by("$root/compiler.csv","issue");
my $receipt=index_by("$root/predictions.csv",qw(issue model));
my %totals;
my @summary=qw(parsed methods boundMethods nodes edges syntax decl_local decl_parameter decl_instance decl_static unboundAccess unvisitedSites);
my @separate=qw(ACE BIGTOP CLOUDSTACK FOP HTRACE TUSCANY);
is_deeply([sort grep {$families->{$_}{family} eq 'separate'} keys %$families],\@separate);
is(scalar keys %$families,17);
is(scalar keys %$tree,35);
is(scalar keys %$stream,70);
is(scalar keys %$graphs,70);
is(scalar keys %$receipt,36);
my @ids=sort keys %$tree;
for my $t ($elig,$mask,$overlap) {is_deeply([sort keys %$t],\@ids)}
for my $k (@ids) {
    my ($project)=split /-/,$k;
    my ($e,$o,$t,$m)=map {$_->{$k}} ($elig,$overlap,$tree,$mask);
    my $clean=0+!(grep {length} @$o{qw(raw words source)});
    my $unique=0+!(grep {length} @$o{qw(within_raw within_words within_source)});
    my $primary=0+!!($clean && $e->{scope} eq 'remote' && $e->{strict} && !$e->{frame_gold});
    is($m->{family},$families->{$project}{family},$k);
    is_deeply([@$e{qw(clean primary unique)}],[$clean,$primary,$primary && $unique],"$k eligibility");
    my @cols=qw(strict frame_gold strict6 clean primary unique outside gold retrieved initialized);
    is_deeply([@$e{@cols}],[@$m{@cols}],"$k mask");
    my $base=$graphs->{"$k/prior"};
    for my $view (qw(prior all)) {
        my $g=$graphs->{"$k/$view"};
        my $s=$stream->{"$k/$view"};
        my @fields=sort keys %$s;
        is_deeply([@$s{@fields}],[@$g{@fields}],"$k/$view receipt");
        like($s->{$_},qr/^[0-9a-f]{64}$/,"$k/$view $_") for qw(digest sha256 roots_sha256 version);
        is_deeply([@$g{qw(repo parent tree manifest parsed)}],[@$t{qw(repo parent tree java_manifest_sha256 regular_java)}],"$k/$view tree");
        my @structure=(qw(digest methods boundMethods nodes edges syntax sourceInvocations siteSource siteOther siteUncertain unvisitedSites boundAccess unboundAccess),grep {/^(var|edge_|decl_)/} keys %$base);
        is_deeply([@$g{@structure}],[@$base{@structure}],"$k/$view same graph");
        for my $group (qw(local parameter field)) {
            my $p="var_".$group."_";
            is($g->{$p."syntax"},sum(map {0+($g->{$p.$_}||0)} qw(mapped unbound)),"$k/$view $group");
        }
    }
    for my $group ('all',($primary?'hard':())) {
        $totals{$group}{$_}+=0+($base->{$_}||0) for @summary;
    }
}
is_deeply([@{$totals{all}}{@summary}],[59708,423428,410243,8660401,12506134,599,429434,443948,111639,61313,111670,0]);
is_deeply([@{$totals{hard}}{@summary}],[9452,59156,56722,1111522,1606203,4,56403,54958,15664,8897,15998,0]);
my @hard=grep {$mask->{$_}{primary}} @ids;
is_deeply(\@hard,[qw(ACE-307 FOP-3129 TUSCANY-1939 TUSCANY-2229)]);
is_deeply([sort keys %$compiler],\@hard);
for my $k (@hard) {
    my $b=$compiler->{$k};
    is($mask->{$k}{family},'separate');
    is($b->{declarations},$graphs->{"$k/all"}{methods});
    is($b->{isolated},0);
    for my $model (qw(initialized fusion registered field dispatch clause union isolated two)) {
        my $r=$receipt->{"$k/$model"};
        is($r->{pool},$b->{pool},"$k $model");
        is($r->{candidate_order},$receipt->{"$k/initialized"}{candidate_order});
        like($r->{scores},qr/^[0-9a-f]{64}$/);
        ok($r->{ahead}<10 && $r->{ahead}+$r->{tied}>=10);
    }
    for my $rule (qw(isolated two)) {
        is($receipt->{"$k/$rule"}{scores},$receipt->{"$k/union"}{scores},"$k $rule unchanged") unless $b->{$rule};
    }
}
is(sum(map {$_->{two}} values %$compiler),9);
my $roles=index_by('results/eighteenth-roles.csv',qw(issue id));
my $labels=index_by('results/eighteenth-edits.csv',qw(issue id));
my $orders=index_by("$root/evaluation/edits.csv",qw(issue id));
my $ranks=index_by("$root/evaluation/ranks.csv",qw(issue model));
my $cases=index_by("$root/evaluation/cases.csv",'issue');
my $groups=index_by("$root/evaluation/summary.csv",qw(family group model));
my $all=index_by("$root/all-audit.csv",'issue');
my @keys=sort keys %$labels;
is(scalar @keys,8);
is_deeply([sort keys %$cases],\@hard);
is_deeply([sort keys %$_],\@keys) for ($roles,$orders);
for my $key (@keys) {
    like($roles->{$key}{role},qr/^(behavior|support)$/);
    ok(length $roles->{$key}{evidence});
    is($orders->{$key}{initialized},$labels->{$key}{prior_rank});
    is($labels->{$key}{all_receiver},-1);
    is($labels->{$key}{all_values},-1);
}
for my $m (qw(initialized fusion registered field dispatch clause union isolated two)) {
    my ($hits,$behaviors)=(0,0);
    for my $k (@hard) {
        my $c=$cases->{$k};
        my @ed=grep {$labels->{$_}{issue} eq $k} @keys;
        my @beh=grep {$roles->{$_}{role} eq 'behavior'} @ed;
        my $r=$ranks->{"$k/$m"};
        is(scalar @ed,$c->{gold});
        is(sum(map {$labels->{$_}{retrieved}} @ed),$c->{retrieved});
        is($c->{pool},$compiler->{$k}{pool});
        is($c->{pool},$all->{$k}{prior}+$all->{$k}{added});
        is($all->{$k}{hard_targets},0);
        is($c->{$m},min(map {$orders->{$_}{$m}} @ed));
        ok($r->{ahead}>=0 && $r->{tied}>0 && $r->{rank}<=$c->{pool});
        is($r->{ahead}+$r->{tied},$r->{rank});
        is($r->{rank},$c->{$m});
        is($r->{top10},0+($r->{rank}<=10));
        $hits+=$r->{top10};
        ++$behaviors if @beh && min(map {$orders->{$_}{$m}} @beh)<=10;
    }
    is($hits,$m eq 'initialized'?1:2);
    is($behaviors,$hits);
    for my $part (qw(primary unique outside)) {
        for my $family (qw(separate disjoint related)) {
            my $r=$groups->{"$family/$part/$m"};
            my @fields=qw(reports repos need hits reaches_threshold);
            is_deeply([@$r{@fields}],$family eq 'related'?[0,0,'',0,'']:[4,3,4,$hits,0]);
        }
    }
}
done_testing;

use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(load_json digest);
chdir "$FindBin::Bin/.." or die $!;
$ENV{GIT_NO_LAZY_FETCH}=1;
my $root='whole/results/sixteenth';
my $pairs=index_by('results/sixteenth-pairs.csv','issue');
my $cases=index_by("$root/evaluation/cases.csv",'issue');
my $eligible=index_by("$root/eligibility.csv",'issue');
my $audit=index_by("$root/all-audit.csv",'issue');
my $paths=index_by("$root/variable-census/paths.csv",qw(issue method view mode));
my $receipts=index_by("$root/predictions.csv",qw(issue model));
my $ranks=index_by("$root/evaluation/ranks.csv",qw(issue model));
my $channels=index_by("$root/channels.csv",'issue');
my %target=map {$_->{issue}=>$_->{method}} rows("$root/targets.tsv.gz");
my @cohort=sort grep {$eligible->{$_}{primary}} keys %$eligible;
is_deeply(\@cohort,[qw(FREEMARKER-42 MARMOTTA-298 MARMOTTA-657)]);
is_deeply([sort keys %$cases],\@cohort);
is_deeply([sort keys %$channels],\@cohort);
is(scalar keys %$receipts,9);
is(scalar keys %$ranks,9);
my @models=qw(initialized fusion registered);
my %predicted;
for my $q (@cohort) {
    my $c=$cases->{$q};
    my $a=$audit->{$q};
    is($a->{gold},1);
    my @cols=qw(repo unique outside gold retrieved declared_targets target_expr mapped pool values_targets receiver_targets bothcall_targets initialized);
    is_deeply([@$a{@cols}],[@$c{@cols}],$q);
    is_deeply([@{$channels->{$q}}{qw(extra recognized matched invalid)}],[0,0,0,0]);
    is($c->{registered},$c->{fusion});
    my $order=$receipts->{"$q/initialized"}{candidate_order};
    like($order,qr/^[0-9a-f]{64}$/);
    for my $m (@models) {
        my $receipt=$receipts->{"$q/$m"};
        my $rank=$ranks->{"$q/$m"};
        is($receipt->{candidate_order},$order);
        is($receipt->{pool},$a->{pool});
        like($receipt->{scores},qr/^[0-9a-f]{64}$/);
        ok($receipt->{ahead}<10 && $receipt->{ahead}+$receipt->{tied}>=10);
        is($rank->{ahead}+$rank->{tied},$c->{$m});
        is($rank->{rank},$c->{$m});
        ok($rank->{tied}>0 && $rank->{rank}<=$a->{pool});
        my $hit=0+!!($c->{$m}>0 && $c->{$m}<=10);
        is($rank->{top10},$hit);
        $predicted{$q}{$m}=$hit;
    }
    for my $view (qw(prior all)) {
        for my $mode (qw(receiver values)) {
            my $p=$paths->{"$q/$target{$q}/$view/$mode"};
            is($p->{matches},1);
            if ($q eq 'MARMOTTA-298') {
                is($p->{steps},3);
                is($p->{transfers},'store load operand');
                my @steps=map {s/^\d+@.*\.java://r} split / \| /,$p->{points};
                is_deeply(\@steps,[qw(66/write/out 57/instance/out 80/read/out 80/call/<init>)]);
            } else {
                is($p->{steps},-1);
                is($a->{"deep_".$mode."_targets"},0);
            }
        }
    }
}
my $summary=index_by("$root/evaluation/summary.csv",qw(group model));
is(scalar keys %$summary,9);
for my $g (qw(primary unique outside)) {
    my @qs=grep {$g eq 'primary' || $cases->{$_}{$g}} @cohort;
    my %projects=map {$cases->{$_}{repo}=>1} @qs;
    for my $m (@models) {
        my $n=@qs;
        my $need=0;
        ++$need while 5*$need<4*$n;
        my $hits=grep {$predicted{$_}{$m}} @qs;
        my $gains=grep {$predicted{$_}{$m} && !$predicted{$_}{initialized}} @qs;
        my $losses=grep {!$predicted{$_}{$m} && $predicted{$_}{initialized}} @qs;
        is_deeply([@{$summary->{"$g/$m"}}{qw(reports repos need hits gains losses reaches_threshold)}],
            [$n,scalar(keys %projects),$need,$hits,$gains,$losses,0+!!($hits>=$need)]);
    }
}
my $cache=$ENV{SIXTEENTH_INPUTS};
if (!$cache) {
    done_testing;
    exit;
}
sub git_read {
    my ($dir,@cmd)=@_;
    open my $h,'-|','git','-C',$dir,@cmd or die $!;
    local $/;
    my $value=<$h>;
    close $h or die "@cmd failed";
    return $value;
}
sub source {
    my ($dir,$rev,$file)=@_;
    my $raw=git_read($dir,'show',"$rev:$file");
    return ['',split /\r?\n/,$raw];
}
my %descriptions;
for my $prefix (qw(FREEMARKER MARMOTTA)) {
    for my $file (glob("$cache/jira/$prefix/*.json")) {
        for my $r (@{load_json($file)->{issues}}) {
            my $q=$r->{key};
            next unless exists $cases->{$q};
            die $q if exists $descriptions{$q};
            is(digest($r->{fields}),$pairs->{$q}{fields_sha256});
            $descriptions{$q}=$r->{fields}{description};
        }
    }
}
for my $q (@cohort) {
    my ($repo,$parent,$fix)=@{$pairs->{$q}}{qw(repo parent fix)};
    my $dir="$cache/$repo.git";
    is(git_read($dir,'rev-parse',"$fix^"),"$parent\n");
    my ($file)=$target{$q}=~/^(.+\.java):/;
    my $before=source($dir,$parent,$file);
    my $after=source($dir,$fix,$file);
    my $desc=$descriptions{$q};
    if ($q eq 'FREEMARKER-42') {
        like($desc,qr/ERROR[^\r\n]+Underlying collection is not a list, it's java\.util\.TreeSet/);
        my $base=source($dir,$parent,'src/main/java/freemarker/core/BuiltInForSequence.java');
        my $wrapper=source($dir,$parent,'src/main/java/freemarker/ext/beans/CollectionModel.java');
        like($before->[141],qr/firstBI extends BuiltInForSequence/);
        like($base->[35],qr/calculateResult\(\(TemplateSequenceModel\) model\)/);
        like($before->[148],qr/return tsm\.get\(0\)/);
        like(join('',@$wrapper[38..43]),qr/implements\s+TemplateCollectionModel,\s+TemplateSequenceModel/);
        like($wrapper->[73],qr/object instanceof List/);
        like($wrapper->[81],qr/Underlying collection is not a list, it's /);
        like($after->[149],qr/!isBuggySeqButGoodCollection\(model\)/);
        like($after->[168],qr/coll\.iterator\(\)/);
        like($after->[172],qr/return iter\.next\(\)/);
    } elsif ($q eq 'MARMOTTA-298') {
        like($desc,qr/NullPointerException[^\n]*\n[^\n]*SPARQLResultsHTMLWriter\.java:80/);
        like($before->[57],qr/OutputStream out;/);
        like($before->[61],qr/TemplatingService templatingService;/);
        like($before->[65],qr/TemplatingService templatingService\)/);
        like($before->[66],qr/this\.out = out;/);
        like($before->[80],qr/templatingService\.process\(.*new OutputStreamWriter\(out\)/);
        unlike(join('',@$before),qr/templatingService\s*=/);
        like($after->[66],qr/this\.templatingService = templatingService;/);
    } else {
        like($desc,qr/ERROR: aggregate functions are not allowed in GROUP BY/);
        like($before->[798],qr/orderby\.size\(\)/);
        like($before->[802],qr/groupClause\.append\(evaluateExpression\(elem\.getExpr\(\)/);
        like($before->[924],qr/groupClause\s*=\s*buildGroupClause\(\)/);
        like($before->[946],qr/append\("GROUP BY "\)\.append\(groupClause\)/);
        like($after->[854],qr/indexOfAny\(expr, aggregateFuncs\) != -1/);
        like($after->[855],qr/continue;/);
        like($after->[857],qr/append\(", "\)\.append\(expr\)/);
    }
}
done_testing;

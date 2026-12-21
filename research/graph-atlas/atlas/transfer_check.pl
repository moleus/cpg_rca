use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use Digest::SHA qw(sha256_hex);
use JSON::PP qw(decode_json);
use List::Util qw(min sum);

my $mode=shift // '';
die "usage: $0 development|evaluation\n" unless $mode=~/^(development|evaluation)$/;
my $root='whole/results';
my $out="$root/transfer";
my @arms=qw(supplied initialized flow mass boundary body_mass body_boundary fusion);
my %order=map { $arms[$_]=>$_ } 0..$#arms;
sub contents {
    open my $h,'<:raw',$_[0] or die "$_[0] $!";
    local $/;
    return scalar <$h>;
}
sub hit {return 0+($_[0]>0 && $_[0]<=10)}
my $policy=decode_json(contents("$out/policy.json"));
die 'development hash' unless $policy->{development} eq sha256_hex(contents("$out/development.csv"));
for my $family (qw(any-edit body)) {
    my $file="$family/future/weights.csv";
    die "$family weights" unless $policy->{weights}{$file} eq sha256_hex(contents("$root/$file"));
}
my $development=index_by("$out/development.csv",'issue');
my $source=index_by("$root/body/fourteenth/source.csv",'issue');
my $cut=index_by("$out/cutoffs.csv",qw(issue model));
my %totals;
for my $key (keys %$development) {
    my $r=$development->{$key};
    my $meta=delete $source->{$key};
    die "$key population" unless $meta->{rows}==$r->{pool};
    for my $m (@arms) {
        my $c=delete $cut->{"$key/$m"};
        die "$key $m mismatch" unless $c && $c->{order} eq $meta->{order} && $c->{rank}==$r->{$m}
            && $c->{pool}==$r->{pool} && $c->{first}<=10 && $c->{last}>=10;
        $totals{$m}+=hit($r->{$m});
    }
}
die 'development count' unless keys(%$development)==79 && !keys(%$cut) && !keys(%$source);
for my $m (@arms) {
    die "$m count" unless $totals{$m}==$policy->{top10}{$m};
}
my ($winner)=sort { $totals{$b}<=>$totals{$a} || $order{$a}<=>$order{$b} } @arms;
die 'changed choice' unless $winner eq $policy->{primary};
if ($mode eq 'development') {
    print "model,reports,top10,chosen\n";
    print join(',',$_,79,$totals{$_},0+($_ eq $winner)),"\n" for @arms;
    exit;
}

my $cases=index_by("$out/cases.csv",'issue');
my $sealed=index_by("$out/predictions.csv",qw(issue model));
my $body=index_by("$root/body/fifteenth/source.csv",'issue');
my $cohort=index_by("$root/fifteenth/eligibility.csv",'issue');
my $trees=index_by('results/fifteenth-census.csv','issue');
my $groups=index_by("$out/groups.csv",qw(group model));
my $overlap=index_by('results/fifteenth-overlap.csv','issue');
die 'intake count' unless keys(%$trees)==91 && keys(%$cohort)==91;
my %seen_repo=map {$_->{repo}=>1} values %$development;
die 'previous project' if grep {$seen_repo{$_->{repo}}} values %$trees;
my (%leaders,%breakdown,%checked);
for my $t (rows("$out/top.tsv")) {
    push @{$leaders{"$t->{issue}/$t->{model}"}},$t;
}
for my $a (rows("$root/fifteenth/all-audit.csv")) {
    my $k=$a->{issue};
    my $e=delete $cohort->{$k};
    my $tree=delete $trees->{$k};
    my $o=delete $overlap->{$k};
    die "$k inputs" unless $e && $tree && $o && !grep {length($_)} @$o{qw(raw words source)};
    die "$k construction" unless $a->{manifest} eq $tree->{java_manifest_sha256}
        && $a->{parsed}==$tree->{regular_java} && $a->{declarations}+$a->{unmatched}==$a->{pool}
        && $a->{sourceInvocations}==sum(@$a{qw(siteSource siteOther siteUncertain unvisitedSites)});
    die "$k eligibility" unless $a->{primary}==$e->{primary} && $e->{primary}==$e->{clean}*$e->{strict6};
    next unless $e->{primary};
    my $r=delete $cases->{$k};
    my $src=delete $body->{$k};
    die "$k case" unless $r && $src && $r->{registered}==$r->{$winner} && !$development->{$k};
    for my $f (qw(repo pool gold mapped initialized supplied unique outside)) {
        die "$k changed $f" unless $r->{$f} eq $a->{$f};
    }
    die "$k projection" unless $src->{parent} eq $tree->{parent} && $src->{manifest} eq $a->{manifest}
        && $src->{rows}==$r->{pool} && $src->{files}==$a->{parsed};
    for my $m (@arms) {
        my $seal=delete $sealed->{"$k/$m"};
        my $list=delete $leaders{"$k/$m"};
        die "$k $m prediction" unless $seal && $list && $seal->{pool}==$r->{pool}
            && $seal->{candidate_order} eq $src->{order} && $seal->{scores}=~/^[a-f0-9]{64}$/;
        my ($ahead,$tied)=(0,0);
        my (%ids,@correct);
        for my $t (@$list) {
            die "$k $m duplicate" if $ids{$t->{id}}++;
            my $n=grep {$_->{score}>=$t->{score}} @$list;
            die "$k $m tie" unless $t->{rank}==$n && $t->{target}=~/^[01]$/;
            $ahead+=($t->{score}>$seal->{cutoff});
            $tied+=($t->{score}==$seal->{cutoff});
            push @correct,$n if $t->{target};
        }
        die "$k $m cutoff" unless $ahead==$seal->{ahead} && $tied==$seal->{tied} && $ahead+$tied==@$list
            && $ahead<10 && @$list>=min(10,$r->{pool});
        die "$k $m best" if @correct ? min(@correct)!=$r->{$m} : ($r->{$m}>0 && $r->{$m}<=@$list);
        die "$k $m missing" unless $r->{$m}=~/^\d+$/ && ($r->{$m}>0)==($r->{mapped}>0) && $r->{$m}<=$r->{pool};
    }
    my @labels=('all',$r->{repo},$r->{gold}==1?'single':'multiple');
    push @labels,grep {$r->{$_}} qw(unique outside);
    for my $label (@labels) {
        for my $m (@arms,'registered') {
            my $p=$breakdown{"$label/$m"}//={};
            my $score=hit($r->{$m});
            my $base=hit($r->{initialized});
            $p->{n}++;
            $p->{top1}+=($r->{$m}==1);
            $p->{top10}+=$score;
            $p->{gains}+=$score*(1-$base);
            $p->{losses}+=$base*(1-$score);
            $p->{missing}+=($r->{$m}==0);
        }
    }
    $checked{$k}=$r;
}
die 'missing primary' unless keys %checked;
die 'unconsumed records' if grep {keys %$_} ($trees,$cases,$sealed,$body,$cohort,$overlap,\%leaders);
my @fields=qw(n top1 top10 gains losses missing need);
my @lines;
for my $label (sort keys %$groups) {
    my $g=$groups->{$label};
    my $check=delete $breakdown{$label};
    die "$label absent" unless $check || ($label=~m{^(single|multiple)/} && $g->{n}==0);
    $check//={map {$_=>0} @fields};
    $check->{need}=int((4*$check->{n}+4)/5);
    for my $f (@fields) {
        die "$label $f" unless $check->{$f}==$g->{$f};
    }
    push @lines,join(',',@$g{qw(group model)},@$check{@fields});
}
die 'missing groups' if keys %breakdown;
print join(',',qw(group model),@fields),"\n",join("\n",@lines),"\n";

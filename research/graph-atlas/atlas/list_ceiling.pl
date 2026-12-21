use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

my @arms=qw(initialized supplied unchecked checked walk24 walk pair union pair_distance pair_value pair_noncaller);
my @core=qw(initialized checked walk);
my @counts=qw(reports pooled_gold covered_gold initialized checked walk vote_core vote_all core_ceiling ceiling shared unanimous gain_core loss_core gain_all loss_all extended_ceiling);
sub score {
    my ($records,$models)=@_;
    my %scores;
    for my $r (@$records) {
        my $points=0;
        for my $name (@$models) {
            my $rank=$r->{$name};
            die 'invalid rank' unless $rank>0;
            $points+=11-$rank if $rank<=10;
        }
        next unless $points;
        die 'duplicate method' if exists $scores{$r->{id}};
        $scores{$r->{id}}=$points;
    }
    my %ranks;
    for my $k (keys %scores) {
        $ranks{$k}=scalar grep { $_ >= $scores{$k} } values %scores;
    }
    return \%ranks;
}

sub audit {
    my ($r,$records,$check)=@_;
    my $core=score($records,\@core);
    my $all=score($records,\@arms);
    my %mapped=map { $_->{id}=>1 } grep { $_->{edit} } @$records;
    die 'edit IDs' unless keys(%mapped)==$r->{gold} && $r->{gold}==$r->{mapped};
    my %summary;
    for my $m (@arms) {
        my $row=$check->{"$r->{issue}/$m"};
        my @ranked=sort { $a <=> $b } map { $_->{$m} } grep { $_->{$m}<=10 } @$records;
        my $end=$row->{tenth_last}==10 ? 10 : $row->{tenth_first}-1;
        die 'truncated ten' unless @ranked==$end && $row->{tenth_first}<=10 && $row->{tenth_last}>=10;
        for my $rank (@ranked) {
            die 'wrong end of tie' unless $rank==grep { $_<=$rank } @ranked;
        }
        my ($first)=sort { $a <=> $b } map { $_->{$m} } grep { $_->{edit} } @$records;
        die 'best rank' unless $first==$r->{$m} && $first==$row->{rank};
        $summary{$m}=0+($first<=10);
    }
    for my $spec (['core',$core],['all',$all]) {
        my ($name,$rank)=@$spec;
        my @found=grep { $mapped{$_} } keys %$rank;
        $summary{"vote_$name"}=0+!!(grep { $rank->{$_}<=10 } @found);
        $summary{"size_$name"}=scalar keys %$rank;
        $summary{"gain_$name"}=0+($summary{"vote_$name"}>$summary{initialized});
        $summary{"loss_$name"}=0+($summary{"vote_$name"}<$summary{initialized});
        $summary{$name eq 'core' ? 'core_ceiling' : 'ceiling'}=0+!!@found;
        $summary{covered_gold}=scalar @found if $name eq 'all';
    }
    my $hits=grep { $summary{$_} } @arms;
    die 'inconsistent union' unless !!$hits==!!$summary{ceiling};
    $summary{shared}=0+($hits>1);
    $summary{unanimous}=0+($hits==@arms);
    $summary{reports}=1;
    $summary{pooled_gold}=$r->{gold};
    return \%summary;
}

sub main {
    die 'expected output file' unless @ARGV==1;
    my $base='whole/results/alternatives';
    my $marks=index_by("$base/thresholds.csv",qw(issue model));
    my $cases=index_by("$base/cases.csv",'issue');
    my $more=index_by("$base/distance-cases.csv",'issue');
    die 'control population' unless keys(%$more)==232;
    die 'population' unless keys(%$cases)==232 && keys(%$marks)==232*@arms;
    my (%table,%groups,%seen);
    for my $r (rows("$base/top-and-edits.tsv.gz")) {
        die 'duplicate or unknown' if $seen{"$r->{issue}/$r->{id}"}++ || !$cases->{$r->{issue}};
        push @{$table{$r->{issue}}},$r;
    }
    print join(',',qw(wave issue repo size_core size_all),@counts),"\n";
    for my $id (sort keys %$cases) {
        my $r=$cases->{$id};
        my $stats=audit($r,$table{$id},$marks);
        my $extra=$more->{$id};
        die 'control mismatch' unless $extra->{repo} eq $r->{repo} && $extra->{wave} eq $r->{wave} &&
            $extra->{initialized}==$r->{initialized} && $extra->{walk}==$r->{walk};
        my @ranks=@$extra{qw(checked_deep distance24 distance_deep ordinary24 ordinary_deep)};
        die 'invalid control rank' if grep { $_<=0 || $_>$r->{pool} } @ranks;
        $stats->{extended_ceiling}=$stats->{ceiling} || scalar(grep { $_<=10 } @ranks)>0 ? 1 : 0;
        print join(',',@$r{qw(wave issue repo)},@$stats{qw(size_core size_all)},@$stats{@counts}),"\n";
        for my $key ($r->{wave},$r->{repo},($r->{wave} eq 'fourteenth' ? () : 'historical')) {
            $groups{$key}{$_}+=$stats->{$_} for @counts;
        }
    }
    die 'split' unless $groups{historical}{reports}==153 && $groups{fourteenth}{reports}==79;
    open my $fh,'>:raw',$ARGV[0] or die "$ARGV[0] $!";
    print $fh join(',','group',@counts),"\n";
    for my $key (sort keys %groups) {
        print $fh join(',',$key,@{$groups{$key}}{@counts}),"\n";
    }
    close $fh or die "$ARGV[0] $!";
}

main() unless caller;
1;

use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(production);
use AtlasTables qw(rows index_by);
use List::Util qw(min);
my $r="whole/results";
my %types=(
    conversion=>[qw(conversion_schema representation buffer),'type rule'],
    checks=>[qw(validation_config configuration boundary),'empty input','validation boundary'],
    planning=>[qw(planning ordering),'code generation'],
    state=>[qw(checkpoint_state initialization registration context_transfer),'shared state'],
    concurrency=>[qw(concurrency coordination async)],
    lifetime=>[qw(lifecycle network_retry),'resource existence','resource identity','stale reuse marker'],
    recovery=>[qw(failure_handling diagnostic),'observation too late'],
    dispatch=>[qw(dispatch receiver dependency toolchain)],
    uncertain=>[qw(uncertain)],
    nonmethod=>['test expectation','field_only']);
my %group;
for my $name (keys %types) {
    for (@{$types{$name}}) {
        die $_ if exists $group{$_};
        $group{$_}=$name;
    }
}
my %extra=('FREEMARKER-42'=>'dispatch','MARMOTTA-298'=>'initialization','MARMOTTA-657'=>'planning');
my $all=index_by("results/line-ceiling-cases.csv",'issue');
my $bonus=index_by("results/bonus-ceiling.csv",qw(issue model));
my %early;
for my $e (rows("$r/alternatives/top-and-edits.tsv.gz")) {
    next unless $e->{edit} && exists $all->{$e->{issue}};
    die "repeat" if $early{$e->{issue}}{$e->{method}};
    $early{$e->{issue}}{$e->{method}}=$e->{id};
}
my %targets;
for my $e (rows("results/consistent-targets.csv")) {
    next if $e->{overlap} eq 'development';
    die if $targets{$e->{issue}}{$e->{id}};
    $targets{$e->{issue}}{$e->{id}}=$e;
}
my @columns=qw(wave issue repo overlap hypothesis family gold retrieved expr call path consistent hard_hit
    registered hit current_gold current_rank current_hit current_consistent);
print join(',',@columns),"\n";
for my $w (qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth)) {
    my $reviews=$w eq 'sixteenth' ? undef : index_by("$w-reviews.csv","issue");
    my %labels;
    for my $l (rows("$r/$w/targets.tsv.gz")) {
        push @{$labels{$l->{issue}}},$l->{method};
    }
    for my $k (sort grep {$all->{$_}{wave} eq $w} keys %$all) {
        my $a=delete $all->{$k};
        my $b=delete $bonus->{"$k/registered"};
        my $e=delete $targets{$k};
        my $ids=delete $early{$k};
        my $later=($w eq 'fifteenth' || $w eq 'sixteenth');
        die "panel $k" if !!$ids==$later;
        my $h=$reviews ? $reviews->{$k}{hypothesis} : delete $extra{$k};
        die "hypothesis $k" unless $group{$h};
        my %keep=%$e;
        my $labels=$labels{$k};
        die "labels $k" unless @$labels==keys(%keep) && @$labels==$a->{gold} && @$labels==$b->{gold};
        for my $l (@$labels) {
            my ($p)=$l=~/^(.+\.java):\d+-\d+ / or die "$k $l";
            die "historical path $k" unless production($p,$w);
            my $ok=production($p,"nineteenth");
            if ($later) {
                die "unmapped exclusion $k" unless $ok;
                next;
            }
            my $id=delete $ids->{$l} or die "missing $k $l";
            die "unmapped $k $id" unless $e->{$id};
            delete $keep{$id} unless $ok;
        }
        die "remaining $k" if $ids && keys %$ids;
        die "baseline $k" unless $b->{rank}==min(map {$_->{rank}} values %$e);
        die "no production $k" unless !keys(%keep)==($group{$h} eq 'nonmethod');
        my $rank=keys(%keep) ? min(map {$_->{rank}} values %keep) : '';
        my $valid=grep {$_->{consistent}>0} values %$e;
        my $cur=grep {$_->{consistent}>0} values %keep;
        print join(',',@$a{qw(wave issue repo overlap)},$h,$group{$h},@$a{qw(gold retrieved target_expr)},
            @$a{qw(deep_bothcall_targets deep_receiver_targets)},$valid,$a->{hard_hit},
            @$b{qw(rank hit)},scalar keys(%keep),$rank,0+($rank ne '' && $rank<=10),$cur),"\n";
    }
}
die "keys" if keys(%extra) || keys(%early) || keys(%targets) || grep {$_->{wave} ne 'seventeenth'} values %$all;

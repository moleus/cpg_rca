use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min);
my $detailed=@ARGV==1 && $ARGV[0] eq 'details';
die 'expected optional details' if @ARGV && !$detailed;
my $ranks=index_by('results/recurrent-paired.csv','issue');
my $roots=index_by('results/root-effect.csv','issue');
my $depth=index_by('results/strict-depth.csv','issue');
my $targets=index_by('results/consistent-targets.csv','issue','id');
my (%groups,%edits);
for my $e (rows('whole/results/pm-transfer/depth.csv')) {
    my $k=$e->{issue};
    my $t=delete $targets->{"$k/$e->{id}"} or die $k;
    next if $t->{overlap} eq 'development';
    die $k unless $t->{original}==$e->{deep_receiver};
    push @{$edits{$k}},$e;
}
die 'coverage' if keys %$targets || keys(%edits)!=228;
my @flags=qw(retrieved call receiver consistent hard promoted any10 joint10 joint100 blind100);
print join(',',qw(issue repo family overlap gold best),@flags),"\n" if $detailed;
for my $k (sort keys %$depth) {
    my $d=$depth->{$k};
    my $r=delete $ranks->{$k} or die $k;
    my $root=delete $roots->{$k} or die $k;
    die $k if grep {$r->{$_} ne $d->{$_}} qw(group repo overlap family);
    my @e=@{delete $edits{$k}};
    my @reach=grep {$_->{deep_receiver}>0} @e;
    my @call=grep {$_->{deep_bothcall}>0} @e;
    die $k unless @e==$d->{gold} && @e==$root->{mapped} && @reach==$root->{deep_receiver_targets}
        && @call==$root->{deep_bothcall_targets} && ($d->{receiver}>0)==!!@reach && ($d->{nearest}>0)==!!@call;
    my $best=$r->{all_orders};
    die $k unless $best>0 && $best<=min(@$r{qw(base remote earlier penalty remote_penalty)});
    next if $d->{group} eq 'near';
    my %b=(retrieved=>$d->{retrieved}>0,call=>!!@call,receiver=>!!@reach,consistent=>$d->{consistent}>0,
        hard=>$root->{hard_targets}>0,promoted=>$r->{remote}<=10,any10=>$best<=10,
        joint10=>(@reach || $best<=10),joint100=>(@reach || $best<=100),blind100=>(!@reach && $best>100));
    my @g=('all',$d->{group},'archive_'.$d->{overlap},'by_'.$d->{family});
    push @g,'one' if @e==1;
    push @g,'many' if @e>1;
    for my $g (@g) {
        my $a=($groups{$g}//={});
        ++$a->{reports};
        ++$a->{project}{$d->{repo}};
        $a->{$_}+=!!$b{$_} for @flags;
        push @{$a->{need}},@reach ? 0 : $best;
    }
    print join(',',$k,@$d{qw(repo family overlap gold)},$best,map {0+!!$b{$_}} @flags),"\n" if $detailed;
}
die 'extra' if keys(%$ranks) || keys(%edits);
exit if $detailed;
print join(',',qw(group reports projects minimum),@flags,'min_rank_with_routes'),"\n";
for my $g (sort keys %groups) {
    my $x=$groups{$g};
    my $n=$x->{reports};
    my $need=int((4*$n+4)/5);
    my @best=sort {$a<=>$b} @{$x->{need}};
    print join(',',$g,$n,scalar keys %{$x->{project}},$need,@$x{@flags},$best[$need-1]),"\n";
}

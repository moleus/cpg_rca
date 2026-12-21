use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
chdir "$FindBin::Bin/.." or die $!;
my $dir='whole/results';
my $scores=index_by("$dir/empty-accumulator.tsv",qw(issue id));
my (%tier,%statistics,%review);
for my $w (qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth)) {
    for my $r (rows("$dir/failure-signals/$w-matches.tsv")) {
        next unless $r->{negative_end};
        my $id="$r->{issue}/$r->{id}";
        my $s=delete $scores->{$id} or die "missing $id";
        die $id unless $s->{score}=~/^[01]$/;
        push @{$tier{$r->{issue}}},[$r->{id},$r->{edited}] if $s->{score};
    }
    for my $r (rows("$dir/failure-signals/$w.csv")) {
        my ($k,$base,$rank)=@$r{qw(issue base recovered)};
        my $next=$rank;
        if ($tier{$k}) {
            die "ambiguous upgrade $k" unless @{$tier{$k}}==1 && $tier{$k}[0][1];
            $next=1;
            push @{$review{$k}},[$base,$r->{baseline},$rank,$next];
        }
        my $n=$statistics{$base}//=[0,0,0,0];
        my ($a,$b)=map {0<$_ && $_<=10} ($rank,$next);
        ++$n->[0];
        $n->[1]+=$a;
        $n->[2]+=$b;
        $n->[3]+=$a!=$b;
    }
}
is_deeply($scores,{},'each syntax prediction joins a lexical match');
is_deeply(\%tier,{'OODT-427'=>[[4237,1]]},'one edited method in the highest tier');
is_deeply(\%review,{'OODT-427'=>[['initialized',335,6,1],['fusion',338,3,1]]},'rank at each stage');
is_deeply(\%statistics,{initialized=>[240,72,72,0],fusion=>[87,30,30,0]},'no Top 10 changes across all reports');
done_testing();

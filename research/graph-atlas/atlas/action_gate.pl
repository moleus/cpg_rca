use strict;
use warnings;
my ($path)=@ARGV;
open my $f,'<',$path or die $!;
my $header=<$f>;
chomp $header;
my @names=split /,/,$header;
die "input" unless $names[0] eq 'issue' && $names[14] eq 'word_count' && $names[-1] eq 'both';
my (%groups,%keys);
while (<$f>) {
    chomp;
    my @v=split /,/,$_,-1;
    die "schema" unless @v==@names && !$keys{$v[0]}++ && !grep { !/^\d+$/ } @v[2..$#v];
    my %r;
    @r{@names}=@v;
    for my $label (qw(initialized distance literal direct direct_distance words words_distance both)) {
        die "$v[0] $label" if $r{$label}>$r{pool} || !!$r{$label}!=!!$r{mapped};
    }
    die "empty changes" if !$r{word_count} && $r{both}!=$r{direct_distance};
    push @{$groups{intake}},\%r;
    next unless $r{primary};
    push @{$groups{primary}},\%r;
    push @{$groups{"repo/".$r{repo}}},\%r;
    push @{$groups{unique}},\%r if $r{unique};
    push @{$groups{outside}},\%r if $r{outside};
    push @{$groups{without_falcon}},\%r if $r{repo} ne 'falcon';
}
close $f or die $!;
die "intake" unless keys(%keys)==215 || keys(%keys)==180;
sub hit { return $_[0]>0 && $_[0]<=10 ? 1:0 }
print "group,max_proposals,reports,enabled,boosted,boosted_targets,initialized,distance,with_direct,with_words,combined,won_vs_distance,lost_vs_distance,won_vs_direct,lost_vs_direct\n";
for my $name (sort keys %groups) {
    for my $max (0,1,2,3,5,10,'all') {
        my @total=(0)x13;
        for my $r (@{$groups{$name}}) {
            my $take=$max eq 'all' || $r->{word_count}<=$max;
            my ($p,$d,$b)=map { hit($r->{$_}) } qw(initialized distance direct_distance);
            my $c=hit($r->{$take ? 'both':'direct_distance'});
            my $a=hit($r->{$take ? 'words_distance':'distance'});
            my @line=(1,0+($take && $r->{word_count}>0),$take?$r->{word_count}:0,
                      $take?$r->{word_targets}:0,$p,$d,$b,$a,$c,$c&&!$d,$d&&!$c,$c&&!$b,$b&&!$c);
            $total[$_]+=$line[$_] for 0..$#total;
        }
        die "$name $max" unless $total[8]+$total[10]==$total[5]+$total[9] &&
            $total[8]+$total[12]==$total[6]+$total[11];
        print join(',',$name,$max,@total),"\n";
    }
}

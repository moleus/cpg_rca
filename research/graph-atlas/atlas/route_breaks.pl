use strict;
use warnings;
sub read_rows {
    my ($path)=@_;
    open my $h,'<',$path or die "$path $!";
    chomp(my $line=<$h>);
    my @cols=split /,/,$line;
    my %rows;
    while (<$h>) {
        chomp;
        my @v=split /,/,$_,-1;
        die "$path line $." unless @v==@cols;
        my %r;
        @r{@cols}=@v;
        die $r{issue} if $rows{$r{issue}};
        $rows{$r{issue}}=\%r;
    }
    return \%rows;
}
sub hit {$_[0]>0 && $_[0]<=10}
my %count=(ninth=>32,tenth=>41,eleventh=>45,twelfth=>26);
my %seen;
my @out=qw(anchors logMethods logs stack frameCalls gold mapped values_targets receiver_targets
    deep_receiver_targets deep_bothcall_targets raw_exact_targets raw_methods_targets initialized stored supplied);
print join(',',qw(wave issue repo),@out,qw(plain_best residual_best joint_best stage)),"\n";
for my $wave (qw(ninth tenth eleventh twelfth)) {
    my $base="whole/results/$wave";
    my $audit=read_rows("$base/all-audit.csv");
    my $scores=read_rows("$base/residual.csv");
    my @list=sort grep {$audit->{$_}{primary}} keys %$audit;
    die $wave unless @list==$count{$wave} && @list==keys %$scores;
    for my $k (@list) {
        my $a=$audit->{$k};
        my $s=$scores->{$k} or die $k;
        die $k if $seen{$k}++ || $a->{gold}!=$a->{mapped};
        for my $field (qw(repo pool initialized mapped)) {
            die "$k $field" unless $a->{$field} eq $s->{$field};
        }
        my $roots=$a->{logs}+$a->{frameCalls};
        my $deep=$a->{deep_receiver_targets};
        die $k if !$roots && $deep || $a->{receiver_targets}>$deep || $deep>$a->{gold};
        my @best=@$s{qw(plain_best residual_best joint_best)};
        my $stage=hit($a->{initialized})?'initialized':
            (grep {hit($_)} @best)?'text':
            $a->{values_targets}?'value':
            $a->{receiver_targets}?'receiver':
            $deep?'depth':
            !$roots?'no_seed':
            $a->{deep_bothcall_targets}?'call_only':'disconnected';
        print join(',',$wave,$k,$a->{repo},@$a{@out},@best,$stage),"\n";
    }
}
